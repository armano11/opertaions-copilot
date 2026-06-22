"""
Triage agent powered by NVIDIA NIM (Llama 3.1).

Uses the OpenAI AsyncOpenAI client pointed at the NIM endpoint to
classify inbound emails into structured TriageResponse objects.
All failures are logged with full context.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from openai import (
    AsyncOpenAI,
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
)

from app.config import settings
from app.schemas import TriageResponse

logger = logging.getLogger(__name__)

# ── Async OpenAI client (pointed at NVIDIA NIM) ─────────────────────

client = AsyncOpenAI(
    api_key=settings.NVIDIA_API_KEY,
    base_url=settings.NVIDIA_BASE_URL,
)

# ── System prompt ────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
You are an Operations Copilot – a world-class email triage AI agent.

Your task: analyse the user-supplied email and return a single JSON
object with EXACTLY these keys (no markdown fences, no extra text):

{
  "intent": one of "sales_demo" | "bug_report" | "partnership" |
            "job_application" | "support_request" | "other",
  "priority": one of "high" | "medium" | "low",
  "summary": a plain-English summary of the email in UNDER 20 words,
  "next_action": a single, concrete actionable step the ops team
                 should take next,
  "confidence_score": a float between 0.0 and 1.0 representing your
                      confidence in the classification,
  "matched_issue": a string representing the matched issue from the available documentation, or null if no documentation is provided or no match is found,
  "matched_solution": a string representing the corresponding solution from the documentation, or null if no documentation is provided or no match is found
}

Classification rules:
- "high" priority → revenue-impacting, time-sensitive, or critical-bug
  emails.
- "medium" priority → standard business requests or feature asks.
- "low" priority → informational, newsletters, or non-urgent messages.
- If the email is ambiguous, set confidence_score below 0.6.
- Return ONLY the raw JSON object.  No preamble.  No explanation.
"""


# ── Public API ───────────────────────────────────────────────────────


async def process_email_triage(
    email_text: str, notion_docs: list[dict[str, Any]] | None = None
) -> TriageResponse:
    """Classify *email_text* via NVIDIA NIM, match against *notion_docs*,
    and return a validated TriageResponse.

    Raises
    ------
    RuntimeError
        When the NIM API call itself fails (connection / timeout / HTTP).
    ValueError
        When the model returns unparseable or schema-invalid JSON.
    """
    raw_content = await _call_nim(email_text, notion_docs)
    return _parse_and_validate(raw_content)


# ── Internal helpers ─────────────────────────────────────────────────


async def _call_nim(
    email_text: str, notion_docs: list[dict[str, Any]] | None = None
) -> str:
    """Send the email and optional Notion docs to the NIM chat completions endpoint."""
    logger.info(
        "Calling NIM – model=%s  email_length=%d chars  docs_count=%d",
        settings.NVIDIA_MODEL_NAME,
        len(email_text),
        len(notion_docs) if notion_docs else 0,
    )

    # Format the Notion docs context if provided
    doc_context = ""
    if notion_docs:
        docs_list = []
        for d in notion_docs:
            issue = d.get("property_issue") or d.get("issue") or ""
            solution = d.get("property_solution") or d.get("solution") or ""
            if issue or solution:
                docs_list.append(f"Issue: {issue} | Solution: {solution}")
        if docs_list:
            doc_context = "\n".join(docs_list)

    # Construct the user message content
    user_content = f"User Email:\n{email_text}\n"
    if doc_context:
        user_content += (
            f"\nAvailable Documentation:\n{doc_context}\n\n"
            f"Task additions:\n"
            f"1. Identify the primary issue from the email.\n"
            f"2. Match it to the most relevant 'Issue' in the Available Documentation.\n"
            f"3. Include that 'Issue' in the 'matched_issue' field of your response JSON.\n"
            f"4. Include the corresponding 'Solution' in the 'matched_solution' field of your response JSON."
        )

    try:
        response = await client.chat.completions.create(
            model=settings.NVIDIA_MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            temperature=0.1,
            max_tokens=512,
            response_format={"type": "json_object"},
        )
    except APIConnectionError as exc:
        logger.error("NIM connection failed: %s", exc, exc_info=True)
        raise RuntimeError(
            "Could not connect to NVIDIA NIM. "
            "Verify NVIDIA_BASE_URL and network connectivity."
        ) from exc
    except APITimeoutError as exc:
        logger.error("NIM request timed out: %s", exc, exc_info=True)
        raise RuntimeError("NVIDIA NIM request timed out.") from exc
    except APIStatusError as exc:
        logger.error(
            "NIM returned HTTP %s: %s", exc.status_code, exc.message, exc_info=True
        )
        raise RuntimeError(
            f"NVIDIA NIM error (HTTP {exc.status_code}): {exc.message}"
        ) from exc

    content: str | None = response.choices[0].message.content
    if not content:
        logger.error("NIM returned an empty completion. Full response: %s", response)
        raise ValueError("Model returned an empty response.")

    logger.debug("NIM raw output: %s", content)
    return content


def _parse_and_validate(raw: str) -> TriageResponse:
    """Parse raw model JSON into a validated TriageResponse."""
    # Defensively strip markdown code fences the model might add
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    try:
        data: dict[str, Any] = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse model output as JSON.\nRaw:\n%s", raw)
        raise ValueError(f"Model did not return valid JSON: {exc}") from exc

    try:
        return TriageResponse.model_validate(data)
    except Exception as exc:
        logger.error(
            "Model JSON failed schema validation.\nData: %s\nError: %s", data, exc
        )
        raise ValueError(f"Model output failed validation: {exc}") from exc
