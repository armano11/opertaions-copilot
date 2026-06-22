"""
Pydantic v2 request / response schemas for the Operations Copilot.

Every schema uses explicit typing, Field constraints, and
model_validator for strict validation so malformed payloads are
rejected before they ever reach business logic.
"""

from __future__ import annotations

from typing import Literal, Union, Dict, Any, List

from pydantic import BaseModel, Field, model_validator


# ── Request ──────────────────────────────────────────────────────────


class TriageRequest(BaseModel):
    """Inbound payload containing the raw email body to triage."""

    email_body: str = Field(
        ...,
        min_length=1,
        max_length=50_000,
        description="The full text of the email to classify.",
    )
    notion_docs: List[Dict[str, Any]] = Field(
        default=[],
        description="This will hold the full list from Notion.",
    )


# ── Response ─────────────────────────────────────────────────────────


class TriageResponse(BaseModel):
    """Structured classification result returned by the triage agent."""

    intent: Literal[
        "sales_demo",
        "bug_report",
        "partnership",
        "job_application",
        "support_request",
        "other",
    ] = Field(
        ...,
        description="Detected intent category of the email.",
    )

    priority: Literal["high", "medium", "low"] = Field(
        ...,
        description="Urgency level assigned to this email.",
    )

    summary: str = Field(
        ...,
        max_length=200,
        description="Concise summary of the email (under 20 words).",
    )

    next_action: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="A single, concrete next step to take.",
    )

    confidence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Model confidence in its classification (0.0 – 1.0).",
    )

    matched_issue: Union[str, None] = Field(
        default=None,
        description="The matched issue from the Notion documentation.",
    )

    matched_solution: Union[str, None] = Field(
        default=None,
        description="The solution corresponding to the matched issue.",
    )

    # ── Extra validation ─────────────────────────────────────────────

    @model_validator(mode="after")
    def _validate_summary_word_count(self) -> "TriageResponse":
        """Enforce the 20-word ceiling on the summary field."""
        word_count = len(self.summary.split())
        if word_count > 20:
            raise ValueError(
                f"summary must be under 20 words, got {word_count}."
            )
        return self


class DraftRequest(BaseModel):
    """Payload for generating a draft reply."""
    email_body: str
    retrieved_docs: str


class DraftResponse(BaseModel):
    """Response containing the generated draft reply."""
    draft_reply: str
    confidence: str
