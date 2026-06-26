---
name: qa-tester
description: Use this before submission, and after any significant change, for ANY domain, to systematically test the whole deployed service end to end against structural correctness, edge cases, and adversarial safety probes. Also use it to sanity-check that spec-extractor, schema-builder, pipeline-integrator, and deployer actually produced a coherent result together, not just individually correct pieces.
---

# QA Tester

## Why this exists (rubric mapping)
This is the gate that catches regressions across every category before
submission: schema (15), reasoning correctness on edge cases (part of
the 35), safety (20), and latency/reliability (10). It's also where
the tie-breakers (safety score, evidence reasoning score, schema
validity, reliability) actually get decided, since those are scored
from how the live service behaves under exactly this kind of probing.

## When to use
Before submission. Also any time a change touches schema, reasoning,
safety, or deployment, to make sure nothing regressed.

## Instructions

1. Run `references/qa_runner.py` against the LIVE deployed URL, not
   just localhost:
   ```
   python qa_runner.py https://your-service-url.com /your-endpoint-path
   ```
2. Before running it, open the script and fill in `REQUIRED_FIELDS`
   and `EXPECTED_ENUMS` from SPEC.md. They ship with the mock task's
   example values; replace them with tonight's real contract.
3. The script's checks are domain-agnostic by design: it doesn't know
   or care what your categories are. It verifies status codes, JSON
   validity, required fields present, enum membership, latency
   thresholds, and a global scan for forbidden safety-violation
   patterns in EVERY string field of the response, not just the field
   you expect to contain them. That last check is deliberately broad,
   adversarial test cases are exactly the ones that show up in a
   field you didn't think to check.
4. Add 2-3 more adversarial cases specific to tonight's real domain
   once you know it, the shipped list is a generic starting point.
5. Walk through the official "Testing Checklist Before Submission"
   from the Team Instructions Manual line by line and confirm each
   item explicitly. Don't assume it passes because the pieces seemed
   fine in isolation, that's exactly how integration bugs slip through
   under time pressure.
6. Don't forget the items that are easy to lose simply by forgetting
   they exist, not by getting them wrong: the README completeness
   check, the "no real secrets committed" confirmation, and the
   90-second architecture video in the tie-breaker list.

## If anything fails
Note which check failed and why, then route back to the responsible
skill: `schema-builder` for schema/field failures, `pipeline-integrator`
for reasoning or safety failures, `deployer` for reachability or
latency failures. Don't patch ad hoc inside the test script itself,
fix it at the source and re-run the full suite, not just the case that
failed, to catch anything the fix might have broken elsewhere.
