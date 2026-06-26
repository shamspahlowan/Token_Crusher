---
name: schema-builder
description: Use this once SPEC.md (the extracted API contract) exists, for ANY domain, to generate the exact Pydantic request/response models, FastAPI endpoint stubs, and validation/error handling that match the contract field-for-field. Re-run any time SPEC.md changes. Triggers regardless of what the specific fields or enums turn out to be tonight.
---

# Schema Builder

## Why this exists (rubric mapping)
API Contract & Schema is worth 15 points and is fully automated: a
typo'd enum value or a missing field makes an otherwise-correct
response unscoreable. This is the cheapest 15 points in the whole
rubric if done carefully, and the most wasteful to lose.

## When to use
After `spec-extractor` produces `SPEC.md`. Re-run whenever `SPEC.md`
is corrected.

## Instructions

1. Read SPEC.md's Request Schema, Response Schema, and Enums sections.
2. Generate Pydantic v2 models:
   - Use `Literal[...]` for every enum field, values copied exactly from
     SPEC.md (case, underscores, spelling).
   - Mark a field `Optional` only if SPEC.md marks it optional.
   - Any field that must be "echoed back" from the request is copied
     through unchanged in code, not regenerated or re-derived.
   - Set `model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)`
     on the request model. Real judge harnesses sometimes send extra
     metadata fields or padded whitespace; rejecting the whole request
     over that is a self-inflicted wound, not correctness.
3. Generate the route(s) using the exact method + path from SPEC.md.
   Do not guess at a path name or "clean it up" to something you think
   reads better.
4. Define a `SAFE_DEFAULT` response dict matching the response schema
   exactly, using the most conservative enum values available (lowest
   trust / highest caution category) and setting any review/escalation
   flag to true. This is what every error handler falls back to.
5. Add a `RequestValidationError` handler returning a small, clean JSON
   body with a 400, not FastAPI's verbose default error body and never
   a raw stack trace.
6. Start from `references/main_template.py` in this skill folder, a
   validated pattern from a prior round. Replace its field names and
   enum values with SPEC.md's, don't keep its specific domain fields if
   SPEC.md says otherwise. The pattern (validation, SAFE_DEFAULT,
   exception handlers) is what's reusable, not the field names.
7. Hand off to `pipeline-integrator` once `GET /health` responds and
   the main endpoint accepts a sample request without error.

## Common mistakes that cost points
- Enum typos (case, underscores) break automated schema scoring even
  when the reasoning is correct.
- Forgetting a "must echo back" field.
- Rejecting requests over harmless extra fields instead of ignoring them.
- Returning `text/html` or default FastAPI error pages instead of JSON
  on a validation failure.
