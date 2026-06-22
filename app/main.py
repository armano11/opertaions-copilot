"""
FastAPI application entry-point for the Operations Copilot.

Endpoints
---------
GET  /healthz        → liveness probe
POST /api/v1/triage  → classify an inbound email via NVIDIA NIM
"""

from __future__ import annotations

import logging
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.agent import process_email_triage
from app.schemas import TriageRequest, TriageResponse

# ── Logging ──────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── FastAPI app ──────────────────────────────────────────────────────

app = FastAPI(
    title="Operations Copilot",
    description=(
        "AI-powered email triage micro-service backed by "
        "NVIDIA NIM (Llama 3.1)."
    ),
    version="0.1.0",
)

# ── CORS (permissive for local dev – tighten for production) ─────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Timing middleware ────────────────────────────────────────────────


@app.middleware("http")
async def log_request_time(request: Request, call_next):
    """Log the wall-clock duration of every HTTP request."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1_000
    logger.info(
        "%s %s → %s  (%.1f ms)",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


# ── Routes ───────────────────────────────────────────────────────────


@app.get("/healthz", summary="Liveness probe", tags=["ops"])
async def healthz() -> dict[str, str]:
    """Return a minimal heartbeat for load-balancers and monitors."""
    return {"status": "ok"}


@app.post(
    "/api/v1/triage",
    response_model=TriageResponse,
    summary="Triage an inbound email",
    tags=["triage"],
)
async def triage_email(payload: TriageRequest) -> TriageResponse:
    """Accept an email body, classify it via the Llama triage agent,
    and return a structured TriageResponse.

    Error codes:
    - **422** – request body fails Pydantic validation (automatic).
    - **502** – upstream NIM API unreachable or returned an error.
    - **500** – unexpected internal failure.
    """
    try:
        result: TriageResponse = await process_email_triage(payload.email_body, payload.notion_docs)
    except RuntimeError as exc:
        # Upstream NIM failures → 502 Bad Gateway
        logger.error("Upstream NIM error: %s", exc, exc_info=True)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except ValueError as exc:
        # Model returned garbage → 502 (not the client's fault)
        logger.error("Model output parsing failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=502,
            detail=f"Model returned an unparseable response: {exc}",
        ) from exc
    except Exception as exc:
        # Catch-all safety net
        logger.critical("Unexpected error in /triage: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Internal server error. Check the logs for details.",
        ) from exc

    logger.info(
        "Triage OK – intent=%s  priority=%s  confidence=%.2f",
        result.intent,
        result.priority,
        result.confidence_score,
    )
    return result


# ── Global exception handler ────────────────────────────────────────


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Log 422 validation errors with the request body for easier debugging."""
    logger.error(
        "Validation error on %s %s. Errors: %s, Body: %s",
        request.method,
        request.url.path,
        exc.errors(),
        exc.body,
    )
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors()},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Last-resort handler – never leak stack traces to the client."""
    logger.critical(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred."},
    )
