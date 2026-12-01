# Security Rules
- Never expose backend secrets, database URLs, or private API keys in `frontend/` code or `NEXT_PUBLIC_*` environment variables.
- Never trust client-supplied `user_id` or `workspace_id` without server-side verification.
- Keep `.env`, `.env.local`, and credential files out of git.
