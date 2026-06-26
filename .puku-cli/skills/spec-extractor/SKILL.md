---
name: spec-extractor
description: Use this the instant ANY official hackathon problem statement, spec, or challenge document is provided this round, no matter what domain it turns out to be (ticket triage, content moderation, fraud scoring, document QA, recommendation, anything). Extracts the exact, binding API contract before a single line of business logic gets written. Always run first. Never assume the real spec matches a previous mock/warmup task's field names, enum values, or endpoint paths just because the theme looks similar.
---

# Spec Extractor

## Why this exists (rubric mapping)
Nothing else can be scored correctly if this step is sloppy. Evidence
Reasoning (35 pts) and API Contract & Schema (15 pts) both depend on
this being exact. A wrong assumption here silently caps your score no
matter how good the logic underneath is.

## When to use
The moment a new official problem statement appears, for ANY domain.
Re-run from scratch every time, even if the task "looks like" something
seen before. Do not diff against memory of a previous task and assume
the rest carries over.

## Instructions

1. Read the entire document fully. Do not summarize from a partial read.
2. Extract these, copied verbatim, no paraphrasing of literal values:
   - **Endpoints**: exact HTTP method + exact path string, case-sensitive
     (e.g. `POST /sort-ticket`). Copy the character string exactly.
   - **Request schema**: every field, type, required/optional, notes
     (e.g. "echo this back unchanged").
   - **Response schema**: every field, type, enum constraint.
   - **Enum tables**: every allowed value, exact spelling/underscores.
   - **Safety rules**: anything the response must never contain or do.
   - **Runtime constraints**: timeouts, resource limits, secrets policy.
3. Write `SPEC.md` at the repo root with this structure:
   ```
   ## Endpoints
   ## Request Schema
   ## Response Schema
   ## Enums
   ## Safety Rules
   ## Runtime Constraints
   ## Assumptions and Open Questions
   ```
4. **Professional habit, not an optional nice-to-have**: real specs are
   often slightly ambiguous or inconsistent (a field mentioned in prose
   but missing from the schema table, an endpoint name that differs
   between two sections of the same document pack). When you hit this,
   do not silently pick an interpretation and move on. Write the
   ambiguity AND the interpretation you chose into "Assumptions and Open
   Questions" so a teammate can override it in seconds instead of
   discovering it during testing. This is exactly the kind of paper
   trail manual reviewers and teammates trust.
5. Never invent a field, enum, or endpoint that isn't explicitly in the
   document. If something is genuinely unspecified, say so, don't guess
   silently.
6. Hand off to `schema-builder` once `SPEC.md` exists and a teammate has
   glanced at "Assumptions and Open Questions."

## Output contract
A complete `SPEC.md` is the deliverable. Nothing downstream should
start until it exists.
