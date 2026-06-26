# QueueStorm Investigator

AI/API SupportOps copilot for digital finance support tickets. Built for
the SUST CSE Carnival 2026 Codex Community Hackathon — Online Preliminary
Round.

See `SPEC.md` for the full API contract (endpoints, request/response
schemas, enums, safety rules, runtime constraints).

## Run locally

```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Endpoints

- `GET /health` — returns `{"status":"ok"}`.
- `POST /analyze-ticket` — accepts a single customer complaint plus a
  short transaction history; returns a structured classification,
  routing, and safe reply.

## Project layout

```
app/
  models.py     # Pydantic v2 request and response models
  safety.py     # Deterministic safety guardrails (Section 8)
  main.py       # FastAPI app, routes, exception handlers
main.py         # Re-exports `app` for `uvicorn main:app`
SPEC.md         # API contract (verbatim from problem statement)
requirements.txt
Dockerfile
```