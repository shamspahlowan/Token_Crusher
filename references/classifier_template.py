"""
Generic, config-driven evidence-scoring classifier.

CATEGORY_RULES below is one illustrative domain, not a guarantee of
tonight's real categories. Replace the dicts' contents to match
SPEC.md; keep the structure (config-driven, not a hardcoded if/elif
chain) since that's what lets this adapt to ANY domain fast.

Design: deterministic reasoning is the floor, always available with
zero external dependencies. An optional AI second opinion layers on
top for low-confidence cases only. See classify() at the bottom.
"""

import logging
import os
import re
from typing import Optional

logger = logging.getLogger("hackathon-api")

# ---------------------------------------------------------------------------
# CONFIG — replace with tonight's real categories/keywords from SPEC.md.
# ---------------------------------------------------------------------------

CATEGORY_RULES = [
    {
        "case_type": "phishing_or_social_engineering",
        "department": "fraud_risk",
        "severity": "critical",
        "keywords_en": ["otp", "pin", "password", "card number", "cvv", "asked for my", "called asking"],
        "keywords_bn": ["ওটিপি", "পিন", "পাসওয়ার্ড", "কার্ড নাম্বার"],
    },
    {
        "case_type": "wrong_transfer",
        "department": "dispute_resolution",
        "severity": "high",
        "keywords_en": ["wrong number", "sent to wrong", "wrong recipient", "wrong account"],
        "keywords_bn": ["ভুল নম্বর", "ভুলে পাঠিয়েছি", "ভুল নাম্বার"],
    },
    {
        "case_type": "payment_failed",
        "department": "payments_ops",
        "severity": "high",
        "keywords_en": ["payment failed", "balance deducted", "transaction failed", "money deducted"],
        "keywords_bn": ["পেমেন্ট ফেইল", "টাকা কেটে নিয়েছে", "ব্যালেন্স কাটা"],
    },
    {
        "case_type": "refund_request",
        "department": "customer_support",
        "severity": "low",
        "keywords_en": ["refund", "changed my mind", "want my money back"],
        "keywords_bn": ["রিফান্ড", "টাকা ফেরত"],
    },
]

DEFAULT_RULE = {"case_type": "other", "department": "customer_support", "severity": "low"}
URGENCY_WORDS = ["urgent", "immediately", "emergency", "scam", "fraud"]

# Crude amount extractor: a number near a currency-ish word, or just a
# standalone reasonably-sized number. Good enough to make summaries
# specific without a full NLP stack under time pressure. Tune the
# pattern if tonight's real domain has different units.
_AMOUNT_PATTERN = re.compile(r"(\d[\d,]*)\s*(taka|tk|bdt)?", re.IGNORECASE)


def _extract_amount(text: str) -> Optional[str]:
    for match in _AMOUNT_PATTERN.finditer(text):
        digits = match.group(1).replace(",", "")
        if digits.isdigit() and int(digits) > 0:
            return digits
    return None


def _score_rules(text_lower: str, raw_text: str) -> list:
    matches = []
    for rule in CATEGORY_RULES:
        score = sum(1 for kw in rule["keywords_en"] if kw in text_lower)
        score += sum(1 for kw in rule["keywords_bn"] if kw in raw_text)
        if score > 0:
            matches.append((score, rule))
    return matches


def _build_summary(case_type: str, amount: Optional[str], channel: Optional[str]) -> str:
    # Built from the actual evidence in THIS ticket, not a fixed string
    # per category. A reviewer reading ten "wrong_transfer" tickets with
    # identical wording reads as templated; this is the cheap fix.
    detail = f" of {amount}" if amount else ""
    via = f" via {channel}" if channel else ""

    templates = {
        "phishing_or_social_engineering": f"Customer reports a suspicious contact{via} requesting sensitive account details; flagged for fraud review.",
        "wrong_transfer": f"Customer reports an unintended transfer{detail}{via} and is requesting recovery.",
        "payment_failed": f"Customer reports a failed transaction{detail}{via} with a possible balance deduction.",
        "refund_request": f"Customer is requesting a refund{detail}{via}.",
        "other": f"Customer submitted a general inquiry{via}.",
    }
    return templates.get(case_type, templates["other"])


def classify_rule_based(message: str, channel: Optional[str] = None, locale: Optional[str] = None) -> dict:
    text = message or ""
    text_lower = text.lower()
    matches = _score_rules(text_lower, text)
    amount = _extract_amount(text)

    if not matches:
        result = dict(DEFAULT_RULE)
        result["confidence"] = 0.4
    else:
        matches.sort(key=lambda m: m[0], reverse=True)
        best_score, best_rule = matches[0]
        result = {
            "case_type": best_rule["case_type"],
            "department": best_rule["department"],
            "severity": best_rule["severity"],
        }
        # Multiple strong matches means genuinely ambiguous evidence,
        # not a confident single answer — reflect that in confidence.
        result["confidence"] = 0.85 if len(matches) == 1 else 0.6

    if any(w in text_lower for w in URGENCY_WORDS) and result["severity"] in ("low", "medium"):
        result["severity"] = "medium" if result["severity"] == "low" else "high"

    result["human_review_required"] = (
        result["severity"] == "critical" or result["case_type"] == "phishing_or_social_engineering"
    )
    result["agent_summary"] = _build_summary(result["case_type"], amount, channel)
    return result


# ---------------------------------------------------------------------------
# Optional AI second opinion, with a circuit breaker. Only called for
# low-confidence rule results, only if a key is actually present.
# Never the only path to an answer — if this whole block is deleted,
# classify() still works end to end.
# ---------------------------------------------------------------------------

_ai_failure_count = 0
_ai_disabled = False
_AI_CIRCUIT_BREAKER_THRESHOLD = 3


async def _try_ai_second_opinion(message: str, rule_result: dict) -> Optional[dict]:
    global _ai_failure_count, _ai_disabled
    if _ai_disabled or not os.environ.get("LLM_API_KEY"):
        return None

    try:
        import httpx  # noqa: F401
        async with httpx.AsyncClient(timeout=6.0):
            # TODO: wire up the real provider call here once a key and
            # provider are confirmed. Keep the timeout short; keep the
            # except wide. Any failure must fall back to rule_result.
            raise NotImplementedError("AI provider call not wired up yet")
    except Exception:
        _ai_failure_count += 1
        logger.warning("AI second opinion failed (%d consecutive)", _ai_failure_count)
        if _ai_failure_count >= _AI_CIRCUIT_BREAKER_THRESHOLD:
            _ai_disabled = True
            logger.warning("AI second opinion disabled for the rest of this session")
        return None


async def classify(message: str, channel: Optional[str] = None, locale: Optional[str] = None) -> dict:
    result = classify_rule_based(message, channel, locale)

    if result.get("confidence", 1.0) < 0.6:
        ai_result = await _try_ai_second_opinion(message, result)
        if ai_result is not None:
            return ai_result

    return result
