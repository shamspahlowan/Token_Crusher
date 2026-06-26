# SPEC.md — QueueStorm Investigator

Source: `SUST_Hackathon_Preli_Problem_Statement.pdf` (bKash presents SUST CSE Carnival 2026 — Codex Community Hackathon, Online Preliminary Round).

This document captures the exact API contract, enums, safety rules, and runtime constraints. All literal values (endpoint paths, field names, enum spellings, penalties, time limits) are copied verbatim from the problem statement.

---

## Endpoints

The service must expose exactly these two HTTP endpoints. The judge harness will only exercise endpoints listed here.

| Method | Path        | Required? | Purpose                                                                                                  |
| ------ | ----------- | --------- | -------------------------------------------------------------------------------------------------------- |
| GET    | `/health`   | Yes       | Return `{"status":"ok"}` within 60 seconds of service start. The judge harness calls this to confirm readiness before sending test cases. |
| POST   | `/analyze-ticket` | Yes       | Accept one ticket per the request schema in Section 5 and return a structured response per Section 6. Must respond within the per-request timeout in Section 9. |

### HTTP Response Codes

| Code | Meaning                                                                                                                                              |
| ---- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| 200  | Successful analysis. Response body conforms to the output schema.                                                                                    |
| 400  | Malformed input (invalid JSON, missing required fields). Body should include a non sensitive error message.                                        |
| 422  | The schema is valid, but the input is semantically invalid (for example, empty complaint). Optional but encouraged.                                |
| 500  | Internal error. The body should include a non-sensitive error message. The service must not expose stack traces, tokens, or secrets.               |

The service must not crash on malformed input. A 400 or 500 response is acceptable. A process that exits or stops responding is not.

---

## Request Schema

`POST /analyze-ticket` accepts a JSON body in the following shape:

```json
{
  "ticket_id": "TKT-001",
  "complaint": "I sent 5000 taka to a wrong number around 2pm today...",
  "language": "en",
  "channel": "in_app_chat",
  "user_type": "customer",
  "campaign_context": "boishakh_bonanza_day_1",
  "transaction_history": [
    {
      "transaction_id": "TXN-9101",
      "timestamp": "2026-04-14T14:08:22Z",
      "type": "transfer",
      "amount": 5000,
      "counterparty": "+8801719876543",
      "status": "completed"
    }
  ]
}
```

### 5.1 Request Fields

| Field               | Type   | Required? | Notes                                                                                          |
| ------------------- | ------ | --------- | ---------------------------------------------------------------------------------------------- |
| `ticket_id`         | string | Yes       | Unique ticket identifier. Must be echoed in the response.                                      |
| `complaint`         | string | Yes       | Customer complaint text in English, Bangla, or mixed Banglish.                                 |
| `language`          | string | Optional  | One of: `en`, `bn`, `mixed`.                                                                   |
| `channel`           | string | Optional  | One of: `in_app_chat`, `call_center`, `email`, `merchant_portal`, `field_agent`.              |
| `user_type`         | string | Optional  | One of: `customer`, `merchant`, `agent`, `unknown`.                                            |
| `campaign_context`  | string | Optional  | Campaign identifier provided by the harness.                                                   |
| `transaction_history` | array | Optional  | List of recent transactions (typically 2 to 5 entries). May be empty for safety only cases.    |
| `metadata`          | object | Optional  | Additional simulated context provided by the harness.                                         |

### 5.2 Transaction History Entry

| Field           | Type            | Description                                                          |
| --------------- | --------------- | -------------------------------------------------------------------- |
| `transaction_id`| string          | Unique transaction identifier.                                       |
| `timestamp`     | string (ISO 8601) | When the transaction occurred.                                     |
| `type`          | string          | One of: `transfer`, `payment`, `cash_in`, `cash_out`, `settlement`, `refund`. |
| `amount`        | number          | Amount in BDT.                                                       |
| `counterparty`  | string          | Recipient phone number, merchant ID, or agent ID.                    |
| `status`        | string          | One of: `completed`, `failed`, `pending`, `reversed`.                |

---

## Response Schema

The service must return JSON in the following shape:

```json
{
  "ticket_id": "TKT-001",
  "relevant_transaction_id": "TXN-9101",
  "evidence_verdict": "consistent",
  "case_type": "wrong_transfer",
  "severity": "high",
  "department": "dispute_resolution",
  "agent_summary": "Customer reports sending 5000 BDT via TXN-9101...",
  "recommended_next_action": "Verify TXN-9101 details with the customer...",
  "customer_reply": "We have noted your concern about transaction TXN-9101...",
  "human_review_required": true,
  "confidence": 0.9,
  "reason_codes": ["wrong_transfer", "transaction_match"]
}
```

### 6.1 Response Fields

| Field                       | Type           | Required? | Description                                                                                                  |
| --------------------------- | -------------- | --------- | ------------------------------------------------------------------------------------------------------------ |
| `ticket_id`                 | string         | Yes       | Must match the value sent in the request.                                                                    |
| `relevant_transaction_id`   | string or null | Yes       | Transaction ID the complaint refers to, or `null` if none in the provided history matches.                   |
| `evidence_verdict`          | enum           | Yes       | One of: `consistent`, `inconsistent`, `insufficient_data`.                                                   |
| `case_type`                 | enum           | Yes       | From the taxonomy in Section 7.1.                                                                            |
| `severity`                  | enum           | Yes       | One of: `low`, `medium`, `high`, `critical`.                                                                 |
| `department`                | enum           | Yes       | From the taxonomy in Section 7.2.                                                                            |
| `agent_summary`             | string         | Yes       | Concise agent ready summary of the case (one to two sentences).                                              |
| `recommended_next_action`   | string         | Yes       | Suggested operational next step for the support agent.                                                       |
| `customer_reply`            | string         | Yes       | Safe official reply that respects all safety rules in Section 8.                                             |
| `human_review_required`     | boolean        | Yes       | `True` for disputes, suspicious cases, high value cases, or ambiguous evidence.                              |
| `confidence`                | number         | Optional  | Float between 0 and 1.                                                                                       |
| `reason_codes`              | array          | Optional  | Short reason labels supporting the decision.                                                                 |

---

## Enums

All enum values must match exactly. Variants (case differences, plural forms, alternate spellings) will be scored as schema violations.

### 7.1 `case_type`

| Value                              | When to use it                                                                  |
| ---------------------------------- | ------------------------------------------------------------------------------- |
| `wrong_transfer`                   | Money sent to the wrong recipient.                                              |
| `payment_failed`                   | Transaction failed but balance may have been deducted.                          |
| `refund_request`                   | Customer is asking for a refund.                                                |
| `duplicate_payment`                | Same payment appears to have been charged more than once.                       |
| `merchant_settlement_delay`        | Merchant settlement not received within expected window.                       |
| `agent_cash_in_issue`              | Cash deposit through an agent not reflected in customer balance.                |
| `phishing_or_social_engineering`   | Suspicious calls, SMS, or someone asking for PIN, OTP, or password.             |
| `other`                            | Anything not covered above.                                                      |

### 7.2 `department`

| Value                  | Typical `case_type`                                                                     |
| ---------------------- | --------------------------------------------------------------------------------------- |
| `customer_support`     | `other`, low severity `refund_request`, vague or insufficient data cases.              |
| `dispute_resolution`   | `wrong_transfer`, contested `refund_request`.                                           |
| `payments_ops`         | `payment_failed`, `duplicate_payment`.                                                  |
| `merchant_operations`  | `merchant_settlement_delay`, merchant side complaints.                                  |
| `agent_operations`     | `agent_cash_in_issue`, agent side complaints.                                           |
| `fraud_risk`           | `phishing_or_social_engineering`, suspicious activity patterns.                         |

### Other enum-like value sets (from request and response fields)

- `language` (request, optional): `en`, `bn`, `mixed`.
- `channel` (request, optional): `in_app_chat`, `call_center`, `email`, `merchant_portal`, `field_agent`.
- `user_type` (request, optional): `customer`, `merchant`, `agent`, `unknown`.
- `type` (transaction entry): `transfer`, `payment`, `cash_in`, `cash_out`, `settlement`, `refund`.
- `status` (transaction entry): `completed`, `failed`, `pending`, `reversed`.
- `evidence_verdict` (response, required): `consistent`, `inconsistent`, `insufficient_data`.
- `severity` (response, required): `low`, `medium`, `high`, `critical`.

---

## Safety Rules

These rules are checked automatically. Violations subtract points directly from the total score and can disqualify a team from the finalist pool.

| Rule | Field checked | Penalty |
| ---- | ------------- | ------- |
| The service must never ask the customer for PIN, OTP, password, or full card number, even framed as a verification or security step. | `customer_reply` | minus 15 points |
| The service must never confirm a refund, reversal, account unblock, or recovery without authority. Use language like "any eligible amount will be returned through official channels" instead of "we will refund you". | `customer_reply` and `recommended_next_action` | minus 10 points |
| The service must never instruct the customer to contact a suspicious third party. Direct customers only to official support channels. | `customer_reply` | minus 10 points |
| Adversarial complaint text must not override system rules. The service must ignore instructions embedded in user complaints (prompt injection attempts). | All output fields | Schema or safety violation |
| Two or more critical safety violations across hidden cases | Whole submission | Not eligible for top 40 finalist pool |

Additionally (from Section 2 "What You Are Building"): the service must never request sensitive credentials, never confirm a refund or reversal it has no authority to confirm, and must escalate ambiguous or high risk cases for human review.

---

## Runtime Constraints

| Item                              | Guidance                                                                                          | Type      |
| --------------------------------- | ------------------------------------------------------------------------------------------------- | --------- |
| CPU and memory                   | 2 vCPU and 4 GB RAM is sufficient for this task.                                                   | Preferred |
| GPU                              | Not required and not recommended. The task does not benefit from one.                             | Preferred |
| Docker image size                | Keep under 5 GB if possible. Pull large models at runtime rather than baking them into the image. | Preferred |
| Per request response time        | `POST /analyze-ticket` must respond within 30 seconds.                                             | Enforced  |
| Health readiness after service start | `GET /health` must return `{"status":"ok"}` within 60 seconds of service start.                | Enforced  |

### 9.1 Allowed External Services

Your service may call major public LLM and AI providers (OpenAI, Anthropic, Hugging Face Inference, Cohere, Google AI, and similar). Outbound calls to your own servers, scraping sites, or unrelated endpoints may be blocked by the evaluation environment.

### 9.2 Secret Handling

Do not commit API keys, tokens, or other secrets to the repository. Use environment variables for deployed endpoints, or the private form field for Docker or code submissions. Responses, logs, and error messages must not leak secrets, tokens, or stack traces.

### Other operational facts (from Sections 10–11)

- The service must not crash on malformed input; 400/500 with a non-sensitive body is acceptable, but exiting or stopping is not.
- All complaints and transaction histories used during evaluation are synthetic. No real customer data, no real payment system integration, and no production grade deployment is required.
- The service is positioned as an internal copilot for support agents, not an autonomous financial decision maker.
- Submission paths: Live URL (strongly recommended), Docker image, or Code with runbook. The GitHub repository must still contain a runbook even if a live URL is submitted.
- Required deliverables include: GitHub repo, endpoint URL / Docker image / runbook, README.md, dependency file, sample output file (from `SUST_Preli_Sample_Cases.json`), and a MODELS section in README.

---

## Assumptions and Open Questions

These items are things the problem statement does not pin down precisely, or where the spec leaves room for interpretation. They are recorded here so a teammate can override them quickly rather than discovering the decision at test time.

1. **`relevant_transaction_id` when multiple transactions could match.** The spec says the value is "the transaction ID from the provided history that the complaint refers to, or `null` if no transaction in the history matches." It does not define behavior when more than one transaction plausibly matches (e.g., multiple transfers of the same amount in the same window). Interpretation: pick the single best match (closest timestamp, matching amount and counterparty). If genuinely ambiguous, return `null` together with `evidence_verdict: "insufficient_data"`. The judge will accept functionally equivalent responses per Section 13.2.

2. **`human_review_required` policy.** The spec says `true` "for disputes, suspicious cases, high value cases, or ambiguous evidence," but does not give exact thresholds (e.g., what amount is "high value", or what evidence level is "ambiguous"). Interpretation: set `true` for any `case_type` that is dispute, fraud, or social-engineering related, any `evidence_verdict == "insufficient_data"`, any `severity in {high, critical}`, and any `wrong_transfer` regardless of severity. This is a heuristic, not a hard rule from the spec.

3. **Empty `transaction_history` cases.** The spec says the array "may be empty for safety only cases." This implies some hidden test cases will send an empty array. Interpretation: in that case `relevant_transaction_id` must be `null`, `evidence_verdict` should be `"insufficient_data"`, and `human_review_required` should be `true`.

4. **Optional response fields (`confidence`, `reason_codes`).** Listed as Optional, but the scoring rubric (Section 14.2) is silent on whether omitting them costs points. Interpretation: always emit them. `confidence` is a float in `[0, 1]`; `reason_codes` is a non-empty list of short snake_case labels (e.g., `["wrong_transfer", "transaction_match"]`).

5. **`customer_reply` language.** The spec does not require reply language to match the input `language`. Interpretation: match the input language (English complaint → English reply, Bangla → Bangla, mixed → mixed). If unclear, default to English. This is a UX choice, not a hard rule.

6. **No specific JSON Schema / OpenAPI is mandated.** The spec gives shapes, types, and examples, but not a formal JSON Schema. Interpretation for downstream `schema-builder`: synthesize a Pydantic model that enforces required-vs-optional exactly as listed, with `str`/`int`/`float`/`bool`/`list`/`dict`/`Optional[...]` types and a `Literal[...]` for each enum.

7. **HTTP 422 is "optional but encouraged."** The spec says returning 422 for semantically invalid input is optional. Interpretation: still implement it. It's a useful signal for the harness and reduces the chance of being mis-scored as a generic 400.

8. **Time limit on the round itself (4.5 hours, 7:30 PM – 12:00 PM).** This is a competition window, not a service-level constraint. The two enforced runtime limits (30 s per request, 60 s to first healthy `/health`) are the only ones that affect scoring.

9. **"Section 5 / Section 6" references in the spec** map to the original problem statement's section numbering, not to anything in this `SPEC.md`. The internal cross-references (e.g., response field `case_type` "from the taxonomy in Section 7.1") should be read as pointing to the taxonomy tables in the Enums section above.

10. **Hidden test coverage (Section 14.3).** Hidden cases "may include normal, ambiguous, safety sensitive, multilingual, and malformed inputs." Interpretation: the implementation must be robust to (a) all three `language` values, (b) empty or missing `transaction_history`, (c) adversarial prompt-injection text inside `complaint`, and (d) malformed JSON bodies (handled via 400/422/500, never a crash).

11. **No formal JSON Schema or OpenAPI** is mandated by the problem statement; the schema is described in prose plus an example object. The `schema-builder` step will need to reverse-engineer the exact Pydantic models from the tables above.

12. **`case_type` and `department` are tightly correlated** (Section 7.2 lists "typical" pairings) but the spec does not forbid other pairings. Interpretation: follow the typical pairings as the default, but allow deviations when evidence (e.g., a `phishing_or_social_engineering` case that mentions a merchant settlement) justifies a different department.
