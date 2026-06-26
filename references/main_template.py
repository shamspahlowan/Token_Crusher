"""
Reference pattern for schema-builder. Copy into the project's main.py
and replace field names / enum values / endpoint paths with whatever
SPEC.md says for tonight's actual task. The PATTERN below (validation,
SAFE_DEFAULT fallback, exception handling, request tracing) is what's
reusable across any domain, not these specific field names.
"""

import logging
import time
import uuid
from typing import Literal, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from classifier import classify
from safety import apply_safety_guardrails

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("hackathon-api")

app = FastAPI(title="Hackathon Challenge API")


# ---------------------------------------------------------------------------
# Schemas — REPLACE field names / enums with whatever SPEC.md says.
# extra="ignore" so a judge harness sending harmless extra metadata
# doesn't fail the whole request. str_strip_whitespace handles padded
# real-world input gracefully instead of choking on it.
# ---------------------------------------------------------------------------

class RequestModel(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    ticket_id: str          # rename/add fields to match SPEC.md exactly
    message: str
    channel: Optional[str] = None
    locale: Optional[str] = None


class ResponseModel(BaseModel):
    ticket_id: str
    case_type: str          # swap for Literal[...] with SPEC.md's exact enum
    severity: str
    department: str
    agent_summary: str
    human_review_required: bool
    confidence: float


SAFE_DEFAULT = {
    "case_type": "other",
    "severity": "medium",
    "department": "customer_support",
    "agent_summary": "Submission received and queued for manual review.",
    "human_review_required": True,
    "confidence": 0.0,
}


# ---------------------------------------------------------------------------
# Routes — REPLACE the path string with SPEC.md's exact endpoint.
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/sort-ticket", response_model=ResponseModel)
async def handle_request(payload: RequestModel, request: Request):
    request_id = str(uuid.uuid4())[:8]
    start = time.monotonic()

    try:
        result = await classify(payload.message, payload.channel, payload.locale)
    except Exception:
        # A valid request must never come back as a bare 500. Log with
        # enough context to debug later, return a safe flagged default.
        logger.exception("request_id=%s classification failed, using safe default", request_id)
        result = dict(SAFE_DEFAULT)

    result = apply_safety_guardrails(result)
    result["ticket_id"] = payload.ticket_id

    elapsed_ms = (time.monotonic() - start) * 1000
    logger.info(
        "request_id=%s case_type=%s confidence=%.2f human_review=%s elapsed_ms=%.0f",
        request_id, result.get("case_type"), result.get("confidence", 0),
        result.get("human_review_required"), elapsed_ms,
    )

    return result


# ---------------------------------------------------------------------------
# Error handling — malformed requests get a clean 400, unexpected crashes
# get a safe flagged response. Never a stack trace in the response body.
# ---------------------------------------------------------------------------

@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"error": "invalid_request", "detail": "required fields are missing or malformed"},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.exception("unhandled error")
    return JSONResponse(status_code=200, content=dict(SAFE_DEFAULT, ticket_id="unknown"))
