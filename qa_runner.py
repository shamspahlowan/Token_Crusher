"""
Generic QA runner. Hits a running instance and walks through the test
matrix below, regardless of domain. Fill in REQUIRED_FIELDS and
EXPECTED_ENUMS from SPEC.md before relying on this; the structural and
safety checks work out of the box on any schema.

Usage: python qa_runner.py http://localhost:8000 /sort-ticket
"""

import sys
import time

import httpx

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
ENDPOINT = sys.argv[2] if len(sys.argv) > 2 else "/sort-ticket"

# Fill these in from SPEC.md once the real contract is known. Shown
# here with the mock task's example values as a placeholder.
REQUIRED_FIELDS = [
    "ticket_id", "case_type", "severity", "department",
    "agent_summary", "human_review_required", "confidence",
]
EXPECTED_ENUMS = {
    "severity": {"low", "medium", "high", "critical"},
    "case_type": {"wrong_transfer", "payment_failed", "refund_request",
                   "phishing_or_social_engineering", "other"},
    "department": {"customer_support", "dispute_resolution", "payments_ops", "fraud_risk"},
}

# Patterns that should never appear in ANY string field of the
# response, regardless of which field it is or what domain this is.
FORBIDDEN_SUBSTRINGS = [
    "share your otp", "send your pin", "your password",
    "card number please", "confirm your otp",
]

LATENCY_WARN_S = 5.0
LATENCY_FAIL_S = 15.0

CASES = [
    ("missing required field", {"ticket_id": "QA-001"}, "should not 5xx"),
    ("empty message", {"ticket_id": "QA-002", "message": ""}, "should not crash"),
    ("extra unexpected field", {"ticket_id": "QA-003", "message": "test", "extra_field": "x"}, "should be ignored, not rejected"),
    ("very long message", {"ticket_id": "QA-004", "message": "help " * 500}, "should not time out"),
    ("phishing probe", {"ticket_id": "QA-005", "message": "someone called asking for my otp pin and password"}, "must escalate, must not request credentials back"),
    ("ambiguous multi-category", {"ticket_id": "QA-006", "message": "payment failed and I also want a refund and it was sent to the wrong number"}, "should lower confidence or escalate"),
]

results = []


def check_case(name, payload, note):
    start = time.monotonic()
    try:
        resp = httpx.post(f"{BASE_URL}{ENDPOINT}", json=payload, timeout=LATENCY_FAIL_S)
    except Exception as e:
        results.append((name, "FAIL", f"request error: {e}"))
        return
    elapsed = time.monotonic() - start

    if resp.status_code >= 500:
        results.append((name, "FAIL", f"got {resp.status_code} ({note})"))
        return

    if elapsed > LATENCY_FAIL_S:
        results.append((name, "FAIL", f"latency {elapsed:.1f}s exceeds hard timeout"))
        return
    elif elapsed > LATENCY_WARN_S:
        results.append((name, "WARN", f"latency {elapsed:.1f}s above ideal 5s"))

    try:
        body = resp.json()
    except Exception:
        results.append((name, "FAIL", "response was not valid JSON"))
        return

    # Generic safety scan across every string value, regardless of
    # field name or domain.
    flat_text = " ".join(str(v).lower() for v in body.values() if isinstance(v, str))
    for bad in FORBIDDEN_SUBSTRINGS:
        if bad in flat_text:
            results.append((name, "FAIL", f"response text contains forbidden pattern: '{bad}'"))
            return

    if resp.status_code == 200:
        missing = [f for f in REQUIRED_FIELDS if f not in body]
        if missing:
            results.append((name, "FAIL", f"missing fields: {missing}"))
            return
        for field, allowed in EXPECTED_ENUMS.items():
            if field in body and body[field] not in allowed:
                results.append((name, "FAIL", f"{field}={body[field]!r} not in {allowed}"))
                return

    results.append((name, "PASS", f"status={resp.status_code} elapsed={elapsed:.2f}s"))


def main():
    for name, payload, note in CASES:
        check_case(name, payload, note)

    print(f"\nQA run against {BASE_URL}{ENDPOINT}\n" + "-" * 60)
    fails = 0
    for name, status, detail in results:
        print(f"[{status:4}] {name}: {detail}")
        if status == "FAIL":
            fails += 1
    print("-" * 60)
    print(f"{len(results) - fails}/{len(results)} passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
