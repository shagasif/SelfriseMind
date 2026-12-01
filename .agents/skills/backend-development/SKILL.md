---
name: backend-development
description: Standards for building FastAPI routes, settings, and tests in SelfriseMind.
---

# Backend Development

- Keep `backend/` independent from `frontend/`.
- Use `pydantic-settings` in `app/core/config.py` for environment variables.
- Use FastAPI `BackgroundTasks` for in-process async tasks (no Redis/Celery).
- Verify all endpoints with `pytest` and `httpx`.
