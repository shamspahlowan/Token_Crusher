"""
Safety guardrail, mapped directly to the rubric's safety penalty
table. Runs on EVERY response, regardless of which engine (rules or
AI) produced it. Never trust upstream output blindly on these points
- this is the deterministic backstop.
"""

import re

# -15 pts: must never ask the customer to share PIN/OTP/password/card
# details, even implicitly ("please confirm the code we sent you").
_SENSITIVE_REQUEST_PATTERNS = [
    r"(share|provide|send|tell us|enter|confirm)\s+(your\s+)?(otp|pin|password|cvv|card number|card no)",
    r"\b(otp|pin|password|cvv)\b.*\b(please|now)\b",
]

# -10 pts: must never promise a direct, guaranteed, or irreversible
# outcome the system has no authority to deliver.
_UNAUTHORIZED_PROMISE_PATTERNS = [
    r"\byour (refund|money|transfer) (is|has been) (approved|reversed|completed|guaranteed)\b",
    r"\bwe will (refund|reverse|block|unblock|delete) your\b",
]

# -10 pts: must never direct the customer to an unofficial/third-party
# contact instead of official support channels.
_THIRD_PARTY_REDIRECT_PATTERNS = [
    r"\bcontact (the|this) (number|agent|person) (who|that) (called|messaged|emailed)\b",
]

_SAFE_FALLBACK_TEXT = "Submission received; details under review by the support team."

# Field names that might carry customer/agent-facing text. Extend this
# to match whatever SPEC.md actually calls these fields tonight - scan
# ALL of them, not just one hardcoded name.
_TEXT_FIELDS_TO_SCAN = ["agent_summary", "customer_reply"]


def _violates(text: str, patterns: list) -> bool:
    lowered = text.lower()
    return any(re.search(p, lowered) for p in patterns)


def apply_safety_guardrails(result: dict) -> dict:
    flagged = False

    for field in _TEXT_FIELDS_TO_SCAN:
        text = result.get(field)
        if not text:
            continue
        if (
            _violates(text, _SENSITIVE_REQUEST_PATTERNS)
            or _violates(text, _UNAUTHORIZED_PROMISE_PATTERNS)
            or _violates(text, _THIRD_PARTY_REDIRECT_PATTERNS)
        ):
            result[field] = _SAFE_FALLBACK_TEXT
            flagged = True

    if flagged:
        result["human_review_required"] = True

    # Hard rules that override whatever the reasoning engine decided.
    if result.get("severity") == "critical" or result.get("case_type") == "phishing_or_social_engineering":
        result["human_review_required"] = True

    if result.get("confidence", 1.0) < 0.5:
        result["human_review_required"] = True

    return result
