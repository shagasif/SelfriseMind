# SelfriseMind — Project Rules (Always-On)

1. **Source of truth:** `PRD.md`, `SAD.md`, and the approved planning docs in `docs/`. Never change product scope without the owner's approval.
2. **Strictly $0 budget:** Use only free and open-source dependencies and free-tier services. Never add paid APIs, subscriptions, or paid fallbacks.
3. **Separate apps:** `frontend/` (Next.js + TypeScript) and `backend/` (FastAPI) are independent applications. Frontend never queries the database directly and never holds private keys.
4. **Workspace isolation:** Every workspace-owned backend query must be scoped by `workspace_id` via `WorkspaceContext` once workspaces are implemented.
5. **Simple background tasks:** Use one FastAPI backend with in-process `BackgroundTasks` and `processing_jobs` retry handling (no Redis, Celery, Procrastinate, or 2nd worker).
6. **Never commit secrets:** Use `.env` / `.env.local` (git-ignored) and keep `.env.example` updated.
7. **Small, verified steps:** Implement one phase at a time, run lint/tests, and explain changes in beginner-friendly language.
