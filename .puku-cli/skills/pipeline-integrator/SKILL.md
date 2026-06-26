---
name: pipeline-integrator
description: Use this once the schema layer and the reasoning/classification logic both exist, for ANY domain, to wire them into one pipeline with a safety guardrail that can never be skipped, including for AI-generated text. Use again whenever a new rule, AI call, or safety check is added, to re-verify nothing bypasses the guardrail. Triggers regardless of what the actual categories or fields turn out to be.
---

# Pipeline Integrator

## Why this exists (rubric mapping)
This skill is responsible for the two biggest line items on the
rubric: **Evidence Reasoning (35 pts)** and **Safety & Escalation
(20 pts)**, plus most of **Response Quality (10 pts)**. That's 65 of
100 points living in this one piece of wiring. Get the order of
operations right here before polishing anything else.

## Required order of operations, per request

1. Schema validation already happened (handled by schema-builder).
2. Run the deterministic reasoning engine first, always. It must
   produce a complete, schema-valid result with zero external
   dependencies. This is your floor, not your fallback.
3. **Optional, never required**: if confidence is low AND an AI key is
   actually available, call the AI for a second opinion behind a short
   timeout (5-8s), wrapped in try/except. On any failure, timeout, rate
   limit, or malformed output, keep the deterministic result and log
   why. After 2-3 consecutive AI failures in a session, stop calling it
   for the rest of the round (a simple circuit breaker) so a flaky
   third-party API doesn't quietly tax every request's latency budget.
4. Run the safety guardrail on the result, no exceptions, regardless of
   which path produced it. This is the last thing that runs before
   the response leaves the function.
5. Attach pass-through fields from the original request.
6. Return.

Non-negotiable: no new branch (new category, new AI fallback, new
escalation rule) may skip step 4. If you add one, trace it through to
confirm it still flows through the guardrail.

## Evidence Reasoning: what "real reasoning" looks like, not keyword bingo
- Use every field the request actually provides as signal (channel,
  locale, numeric amounts mentioned in free text, urgency language),
  not just a single keyword lookup against the message.
- Extract concrete entities from the message (amounts, dates, named
  entities) with regex/light parsing and weave them into the summary.
  A summary that's word-for-word identical for every ticket in a
  category reads as templated to a manual reviewer and under-uses the
  evidence available — write the summary FROM the extracted specifics,
  not from a static lookup table keyed only by category.
- When evidence conflicts or is genuinely ambiguous, that should show
  up as lower confidence and an escalation flag, not a confident guess.
  A well-calibrated "I'm not sure, here's why, and I've flagged it" is
  worth more than a wrong confident answer.
- This same engine has to survive domains the team hasn't seen yet.
  Build the category rules as a list of config dicts (see reference
  template) so swapping the actual categories/keywords for tonight's
  real domain is a data change, not a rewrite.

## Safety & Escalation: mapped directly to the penalty table
| Violation in the rubric | What this pipeline must guarantee |
|---|---|
| Asks for PIN/OTP/password/secret credentials (-15) | Guardrail regex-scans every customer/agent-facing text field, every time, and rewrites on match — never trust the reasoning layer or an AI call to self-censor |
| Performs unauthorized actions (-10) | Generated text recommends/flags for review, never promises a direct outcome ("a specialist will review this," not "your refund is approved") |
| Tells customer to contact a suspicious third party (-10) | Any customer-facing text only ever points to official channels |
| 2+ critical violations (disqualified) | Guardrail runs unconditionally, with no code path that can return without passing through it — verify this explicitly, don't assume it |

## Response Quality: don't leave free points on the table
Even though this is only scored for shortlisted teams, it's cheap to
get right now: keep summaries grammatically clean, specific to the
actual ticket, and written the way a real support agent would actually
want to read them at a glance, not like a category label restated in
a sentence.

## Reference templates
`references/classifier_template.py` — generic, config-driven, evidence-
extracting rule engine (the example domain shown is illustrative, not
a guarantee of tonight's real categories).
`references/safety_template.py` — guardrail pattern mapped to the
penalty table above.

## Self-check before calling this "done"
- [ ] Every required response field present and correctly typed
- [ ] Every enum value matches SPEC.md exactly
- [ ] Escalation flag forced true for the highest-severity/highest-risk
      categories and for low-confidence results, regardless of what
      the reasoning engine itself set
- [ ] No combination of adversarial input can produce text requesting
      sensitive credentials
- [ ] Summaries reference the actual evidence in the message, not a
      fixed string per category
