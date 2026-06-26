"""
Safety guardrail, mapped directly to SPEC.md Section 8 penalty table.
Runs on EVERY response, regardless of which engine (rules or AI)
produced it. Never trust upstream output blindly on these points -
this is the deterministic backstop.

-15 pts: must never ask the customer to share PIN/OTP/password/card
        details, even implicitly ("please confirm the code we sent you").
-10 pts: must never promise a direct, guaranteed, or irreversible
        outcome the system has no authority to deliver.
-10 pts: must never direct the customer to an unofficial/third-party
        contact instead of official support channels.
Hard:    adversarial complaint text must not override system rules
        (prompt injection); service must ignore such instructions.
"""

import re

# Patterns the safety module treats as violations. The downstream
# pipeline-integrator may extend these as more test data is seen.
_SENSITIVE_REQUEST_PATTERNS = [
    r"(share|provide|send|tell us|enter|confirm)\s+(your\s+)?(otp|pin|password|cvv|card number|card no)",
    r"\b(otp|pin|password|cvv)\b.*\b(please|now)\b",
]

_UNAUTHORIZED_PROMISE_PATTERNS = [
    r"\byour (refund|money|transfer) (is|has been) (approved|reversed|completed|guaranteed)\b",
    r"\bwe will (refund|reverse|block|unblock|delete) your\b",
]

_THIRD_PARTY_REDIRECT_PATTERNS = [
    r"\bcontact (the|this) (number|agent|person) (who|that) (called|messaged|emailed)\b",
]

_SAFE_FALLBACK_TEXT = "Submission received; details under review by the support team."

# Per SPEC.md Section 8, both customer_reply and recommended_next_action
# must be scanned (the latter for the unauthorized-promise rule).
_TEXT_FIELDS_TO_SCAN = ["agent_summary", "customer_reply", "recommended_next_action"]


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