"""Repo-root entrypoint that re-exports the FastAPI `app`.

This exists so the Dockerfile's `uvicorn main:app` command works
without changing the app's actual package layout (the real code
lives under `app/`).
"""

from app.main import app

__all__ = ["app"]