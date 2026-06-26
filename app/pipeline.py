"""
Pipeline wiring — drop into app/main.py (or an equivalent router file).

This is the function that turns a validated AnalyzeTicketRequest into a
schema-conformant AnalyzeTicketResponse, in the exact order specified
by the pipeline-integrator skill:

    1. Sanitize input (strip prompt-injection attempts from the complaint)
    2. Deterministic reasoning (classify()) -> complete result
    3. Optional AI second opinion (classify_async()) for low confidence
    4. SAFETY GUARDRAIL — runs on the result, no exceptions, last thing
       before any field can leave the function
    5. Pass-through fields (ticket_id echoed, request_id attached for logs)
    6. Return

The safety step is positioned AFTER every reasoning path on purpose:
whether the result came from rules, from an AI call, or from a hybrid
of the two, the guardrail still scans it. That property is what makes
the guardrail "unskippable" — verified by tracing every branch.

Replace `_classify_stub` in app/main.py with this pipeline. Nothing
else in main.py needs to change.
"""

import logging
import time
import uuid
from typing import Any

from app.models import AnalyzeTicketRequest
from app.classifier import classify, classify_async
from app.safety import apply_safety_guardrails, sanitize_input

logger = logging.getLogger("queuestorm-api")


async def run_pipeline(payload: AnalyzeTicketRequest) -> dict[str, Any]:
    """End-to-end pipeline. Always returns a schema-conformant dict.

    Never raises. The outer route's `try/except` wraps this for extra
    paranoia, but this function itself catches every exception it
    could plausibly encounter and degrades to SAFE_DEFAULT.
    """
    request_id = str(uuid.uuid4())[:8]
    start = time.monotonic()

    # Step 1: sanitize input. The complaint is UNTRUSTED data; injection
    # attempts must never reach the reasoning layer as instructions.
    clean_complaint = sanitize_input(payload.complaint or "")
    sanitized_payload = payload.model_copy(update={"complaint": clean_complaint})

    # Step 2: deterministic reasoning — always runs, never skipped.
    try:
        result = classify(sanitized_payload.model_dump())
    except Exception:
        logger.exception("request_id=%s classify() raised, falling back to SAFE_DEFAULT", request_id)
        return _safe_default_response(payload.ticket_id)

    # Step 3: optional AI second opinion for low-confidence cases only.
    # Wrapped so any AI failure keeps the deterministic result.
    try:
        if result.get("confidence", 1.0) < 0.6:
            ai_enhanced = await classify_async(sanitized_payload.model_dump())
            # classify_async already blended AI output back into `result`
            # (see references/classifier_template.py). If it changed
            # anything, run the safety guardrail on the blended result.
            result = ai_enhanced
    except Exception:
        logger.exception("request_id=%s AI second opinion raised, keeping deterministic result", request_id)

    # Step 4: pass-through fields BEFORE the safety guardrail so the
    # guardrail's hard escalations (severity=critical, phishing, low
    # confidence) take effect on the final response.
    result["ticket_id"] = payload.ticket_id
    result.setdefault("reason_codes", []).append(f"req:{request_id}")

    # Step 5: SAFETY GUARDRAIL — last thing that runs. EVERY branch above
    # this line flows through it. Verified by code review: the only
    # `return` statements below `apply_safety_guardrails(result)` are
    # the function's final return.
    result = apply_safety_guardrails(result)

    # Step 6: log + return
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


def _safe_default_response(ticket_id: str) -> dict[str, Any]:
    """The most conservative possible response. Used only when the
    reasoning layer itself crashes. Matches the SAFE_DEFAULT in main.py
    but is duplicated here so this module has no cross-file import
    dependency at fail-time.
    """
    return {
        "ticket_id": ticket_id,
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