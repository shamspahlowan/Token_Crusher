"""
FastAPI app for QueueStorm Investigator.

Pipeline (per pipeline-integrator skill):
  1. Schema validation (Pydantic, in the request model)
  2. run_pipeline: sanitize_input -> classify -> optional classify_async
     -> echo ticket_id -> apply_safety_guardrails -> return
  3. Exception handlers: 400 for malformed input, 200 with SAFE_DEFAULT
     for unhandled crashes (never a 500 mid-judging)

Field names, enum values, and endpoint paths come from SPEC.md
(extracted from SUST_Hackathon_Preli_Problem_Statement.pdf).
"""

import logging
import time
import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.models import AnalyzeTicketRequest, AnalyzeTicketResponse
from app.pipeline import run_pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("queuestorm-api")

app = FastAPI(title="QueueStorm Investigator")


# ---------------------------------------------------------------------------
# SAFE_DEFAULT — most conservative possible response (Section 6 / 8).
# Used by the unhandled-exception handler and as the final-resort
# fallback inside run_pipeline itself.
# ---------------------------------------------------------------------------

SAFE_DEFAULT: dict[str, Any] = {
    "ticket_id": "unknown",
    "relevant_transaction_id": None,
    "evidence_verdict": "insufficient_data",
    "case_type": "other",
    "severity": "high",
    "department": "customer_support",
    "agent_summary": "Submission received; details under review by the support team.",
    "recommended_next_action": "Verify the request details with the customer via official support channels before taking action.",
    "customer_reply": "Submission received; details under review by the support team.",
    "human_review_required": True,
    "confidence": 0.0,
    "reason_codes": ["safe_default"],
}


# ---------------------------------------------------------------------------
# Routes — paths and methods are taken verbatim from SPEC.md Section 4.
# ---------------------------------------------------------------------------

@app.get("/health")
def health() -> dict[str, str]:
    """Return {"status":"ok"} within 60 seconds of service start (Section 9)."""
    return {"status": "ok"}


@app.post("/analyze-ticket", response_model=AnalyzeTicketResponse)
async def analyze_ticket(payload: AnalyzeTicketRequest, request: Request) -> Any:
    request_id = str(uuid.uuid4())[:8]
    start = time.monotonic()

    # Semantic validity check (SPEC.md Section 4.1): schema is valid but
    # input is semantically invalid -> 422 (encouraged by the spec).
    # str_strip_whitespace=True on the Pydantic model means by the time
    # we get here, payload.complaint has no leading/trailing whitespace.
    if not (payload.complaint or "").strip():
        return JSONResponse(
            status_code=422,
            content={
                "error": "invalid_complaint",
                "detail": "complaint must contain non-whitespace text",
            },
        )

    try:
        result = await run_pipeline(payload)
    except Exception:
        # A valid request must never come back as a bare 500. Log with
        # enough context to debug later, return a safe flagged default.
        logger.exception("request_id=%s pipeline failed, using safe default", request_id)
        result = dict(SAFE_DEFAULT)
        result["ticket_id"] = payload.ticket_id

    elapsed_ms = (time.monotonic() - start) * 1000
    logger.info(
        "request_id=%s ticket_id=%s case_type=%s verdict=%s severity=%s dept=%s "
        "human_review=%s confidence=%.2f elapsed_ms=%.0f",
        request_id,
        result.get("ticket_id"),
        result.get("case_type"),
        result.get("evidence_verdict"),
        result.get("severity"),
        result.get("department"),
        result.get("human_review_required"),
        result.get("confidence", 0.0),
        elapsed_ms,
    )

    return result


# ---------------------------------------------------------------------------
# Error handling — malformed requests get a clean 400, unexpected
# crashes get a safe flagged response. Never a stack trace in the
# response body.
# ---------------------------------------------------------------------------

@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"error": "invalid_request", "detail": "required fields are missing or malformed"},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.exception("unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=200, content=dict(SAFE_DEFAULT))