---
name: testing-and-qa
description: Verification and testing standards for SelfriseMind.
---

# Testing and QA

- Backend: run `pytest` and `ruff check`.
- Frontend: run `npm run lint` and `npm run build` (or `tsc --noEmit`).
- Always verify `/health` and local frontend-to-backend connectivity.
