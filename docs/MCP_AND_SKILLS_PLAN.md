# SelfriseMind — MCP Integrations & Skill-Based Development Plan

**Status:** **Approved ($0 Personal Learning Prototype).** Nothing has been installed or connected yet.
**Audience:** You (beginner developer) + Google Antigravity (AI coding agent).

> **Beginner note — MCP vs Skills vs Rules**
> | Thing | Simple meaning | Example |
> |---|---|---|
> | **MCP server** | A "plug" that gives Antigravity hands to use an outside tool | Read your database schema, open a GitHub pull request, check deploy logs |
> | **Skill** (`SKILL.md`) | A written "how we do this task here" recipe that Antigravity reads only when doing that task | "How to add a new API endpoint in SelfriseMind" |
> | **Rule** (`AGENTS.md` / `.agents/rules/*.md`) | Always-on project laws Antigravity follows every time | "Never put API keys in frontend code" |
>
> MCP = **tools**, Skills = **know-how**, Rules = **non-negotiables**. They work together (PRD §10).

---

## 1. MCP Integrations

### 1.1 Recommended MCP servers

| # | MCP server | What it does for SelfriseMind | When | Permissions / safety |
|---|---|---|---|---|
| 1 | **GitHub MCP** | Create issues per roadmap task, branches, pull requests, read CI results, code review comments | Phase 1 (setup) | Fine-grained token limited to the SelfriseMind repo; no admin/delete scopes |
| 2 | **Supabase MCP** (official) | Inspect tables, run read queries, view logs/advisors, apply migrations **on the dev project**, generate TypeScript types | Phase 1 | **Dev project only** (`project_ref` scoping); **read-only mode by default**; write mode only when you explicitly approve a migration; **never connect to production** |
| 3 | **Context7 MCP** (up-to-date library docs) | Gives Antigravity current documentation for FastAPI, Next.js, Supabase, pgvector, Procrastinate, PydanticAI — prevents outdated code | Phase 1 | Read-only, no secrets |
| 4 | **Chrome DevTools MCP** | Lets Antigravity open the running frontend, click through flows, read console/network errors, check performance and mobile layout | Phase 2 (first UI) | Local dev URLs only |
| 5 | **Railway MCP** (already installed) | Create the single backend `api` service, set environment variables, read deploy logs, check status | Phase 1/2 (first deploy) | Use for free/dev environment only |
| 6 | **Vercel plugin/MCP** (already installed as a plugin) | Frontend deployments, preview URLs, env vars, logs | Phase 2 | Vercel Hobby ($0) non-commercial |
| 7 | **Figma MCP** | Read frames, components, colours and spacing from your Figma designs for accurate UI code | Phase 1 design → Phase 2 onward | Only if you design in Figma; read-only access to the SelfriseMind file |

**Not recommended now:**
- Generic "filesystem"/"terminal" MCP servers — Antigravity already has these built in.
- Unknown community MCP servers — security risk (they can see your code and secrets).
- Production database MCP access — risk of accidental data loss or exposure of learner data.

### 1.2 Configuration principles
1. **Least privilege:** each MCP gets the smallest permission that works.
2. **Separate credentials per environment;** MCP never gets production secrets.
3. **Secrets live in the MCP config / OS keychain, never in the repository.** `mcp_config.json` with tokens must be git-ignored if stored in the project.
4. **Human approval** for any write action to shared infrastructure (migrations, deploys, env var changes).
5. Review the list each phase — remove servers you no longer use.

### 1.3 Which MCP is used in which phase

| Phase | GitHub | Supabase | Context7 | Chrome DevTools | Railway | Vercel | Figma |
|---|---|---|---|---|---|---|---|
| 1 Setup & design | ✅ | ✅ | ✅ | | ✅ | ✅ | ✅ |
| 2 Foundation | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 3–7 Features | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| 8 Hardening & prototype | ✅ | ✅ (read-only) | ✅ | ✅ | ✅ | ✅ | |

---

## 2. Project Customization Layout

Antigravity discovers workspace customizations in `.agents/` at the repository root. Skill files must be named **`SKILL.md`** (uppercase) and start with a YAML header (`name`, `description`). Only the name + description are loaded until a skill is needed (progressive disclosure), so many skills don't slow Antigravity down.

```text
SelfriseMind/
├── AGENTS.md                         # always-on project rules (short!)
├── .agents/
│   ├── rules/
│   │   ├── security.md               # always-on security rules
│   │   └── beginner-communication.md # how Antigravity explains work to the owner
│   └── skills/
│       ├── feature-workflow/SKILL.md
│       ├── frontend-design/SKILL.md
│       ├── backend-development/SKILL.md
│       ├── api-contract/SKILL.md
│       ├── database-architecture/SKILL.md
│       ├── ai-orchestration/SKILL.md
│       ├── document-intelligence/SKILL.md
│       ├── rag-and-grounding/SKILL.md
│       ├── testing-and-qa/SKILL.md
│       ├── security-and-privacy/SKILL.md
│       └── deployment-and-environments/SKILL.md
├── frontend/
├── backend/
└── docs/   (PRD, SAD, these planning docs)
```

The SAD proposed 6 skills; this plan keeps all 6 and adds 5 (`feature-workflow`, `api-contract`, `rag-and-grounding`, `security-and-privacy`, `deployment-and-environments`). Skills are written in **Phase 1**, before any feature code, and improved whenever Antigravity makes a repeated mistake.

---

## 3. Always-On Rules (`AGENTS.md`) — proposed content

Keep this file short (≈40 lines). Proposed rules:

1. Source of truth: `docs/PRD.md`, `docs/SAD.md`, and the approved planning docs in `docs/`. Never change product scope without the owner's approval.
2. Frontend (`frontend/`) and backend (`backend/`) are separate apps. Frontend never queries the database directly and never holds private keys.
3. Every workspace-owned query is scoped by `workspace_id` via the `WorkspaceContext` dependency. No exceptions.
4. Schema changes only through Alembic migrations, after approval.
5. API changes must update the OpenAPI contract and regenerate frontend types (`api-contract` skill).
6. Never commit secrets; use `.env` files that are git-ignored; update `.env.example`.
7. Work in small steps: plan → get approval for anything big → implement → run tests → explain in plain language.
8. Read the matching skill before specialized work (table in §5).
9. Do not install new packages/services without explaining why and getting approval.
10. Never connect MCP tools to production data.

---

## 4. Skills — Purpose and Required Instructions

Each skill should contain: **When to use · Inputs to read first · Step-by-step procedure · Coding standards · Do/Don't list · Validation checklist · Example**. Below is what each must include.

### 4.1 `feature-workflow` (new — the "how we work" skill)
- **Use when:** starting any roadmap task.
- **Instructions:**
  1. Read the roadmap phase and related sections of the planning docs.
  2. Write a short plan (files to touch, API changes, DB changes, tests) and wait for owner approval if it changes DB schema, API contract, dependencies or costs.
  3. Create a git branch `feature/<phase>-<short-name>`.
  4. Backend first if an API is needed → update contract → frontend.
  5. Run lint + tests for every affected app.
  6. Summarize in beginner-friendly language: what changed, how to try it, what's next.
  7. Open a pull request via GitHub MCP with a checklist.
- **Validation:** tests pass, no secrets in the diff, docs updated if behaviour changed.

### 4.2 `frontend-design`
- **Use when:** building pages/components.
- **Instructions:**
  - Stack: Next.js App Router, TypeScript strict, Tailwind, shadcn/ui, TanStack Query, react-hook-form + zod.
  - **Design tokens:** Muted Plum `#633D55` (primary), Mushroom `#D8C8C0` (background), Muted Sage `#899B86` (accent) + generated tonal scales; define as CSS variables for light/dark themes.
  - Folder structure from SAD §5.2; components small and reusable; server components only for static/layout parts, data via the generated API client.
  - Every data view handles **loading, empty, error** states; job-based actions show progress (polling `GET /jobs/{id}`).
  - **Accessibility:** WCAG AA contrast (check plum on mushroom), keyboard navigation, labels, focus rings.
  - **Mobile-first** responsive layouts (Pakistan is mobile-heavy); test at 360 px width.
  - **Multilingual text:** use `dir="auto"` on AI content; Urdu font (e.g. Noto Nastaliq Urdu) for Urdu text; render Markdown + KaTeX.
  - Show grounding badges and citations on AI answers.
  - If Figma MCP is available, read the frame before coding and match spacing/colours.
- **Validation:** `npm run lint`, type-check, component tests, visual check via Chrome DevTools MCP at mobile + desktop.

### 4.3 `backend-development`
- **Use when:** writing FastAPI code.
- **Instructions:**
  - Layering: `api/v1/*` (routes, thin) → `services/*` (business logic) → `repositories/*` (DB access) → `models/*` (SQLAlchemy) ; `schemas/*` (Pydantic).
  - Every protected route uses `get_current_user`; workspace routes use `get_workspace_context` (owner check → 404).
  - Repositories for workspace tables **require** `WorkspaceContext`.
  - Standard error format and error codes (API spec §1.2); never leak stack traces.
  - Long tasks → enqueue via FastAPI `BackgroundTasks` with `processing_jobs` state & retry handling, return 202 + job; never block HTTP requests on slow generation (except streaming chat).
  - Async SQLAlchemy sessions; transactions per request; idempotency keys on costly POSTs.
  - Config via pydantic-settings; no hard-coded model names, URLs or keys.
  - Tools: `uv`, Ruff, pytest.
- **Validation:** `ruff check`, `pytest`, OpenAPI regenerates without errors, new endpoint has tests including a "different user gets 404" test.

### 4.4 `api-contract` (new)
- **Use when:** adding/changing any endpoint or schema.
- **Instructions:**
  1. Check `docs/API_SPECIFICATION.md`; propose changes there first if the endpoint is new.
  2. Implement Pydantic request/response models with examples.
  3. Export OpenAPI (`backend` script) → regenerate frontend types (`openapi-typescript`) → fix TypeScript errors.
  4. Additive changes only in v1; breaking changes need approval.
- **Validation:** frontend type-check passes against new types; spec doc updated.

### 4.5 `database-architecture`
- **Use when:** creating/changing tables, queries, indexes.
- **Instructions:**
  - Follow `docs/DATABASE_SCHEMA.md` conventions: uuid PKs, `timestamptz`, text+CHECK enums, `workspace_id` on workspace tables, composite FKs, soft deletes, append-only history tables.
  - Alembic only; one migration per logical change; always include downgrade; never edit applied migrations.
  - Use Supabase MCP in **read-only** mode to inspect dev DB; apply migrations to dev only after approval.
  - Add indexes for every new filter/sort pattern; HNSW for vectors.
  - Enable RLS (deny-by-default) on every new table.
  - Never write raw SQL with string formatting (SQL injection) — use parameters.
- **Validation:** migration up/down works on a fresh local/dev DB; isolation tests still pass.

### 4.6 `ai-orchestration`
- **Use when:** creating/changing agents, prompts, LLM calls.
- **Instructions:**
  - Follow `docs/AI_AGENT_WORKFLOWS.md`: every agent = Pydantic input/output schema + versioned prompt + tool list + model tier.
  - All model calls go through the **LLM Gateway** (retries, rate-limit `429` handling, usage logging to `ai_runs`, quota check, **no paid fallback**). Support optional Gemini Free, Groq Free, or local Ollama.
  - Agents never call each other directly; use orchestrator workflows/events.
  - `AgentContext` built server-side; `workspace_id` never exposed as a model-controlled parameter.
  - Structured outputs (JSON schema) + validation + one repair retry.
  - Prompt changes bump the version and must run the related eval set.
  - Temperature low for grading/questions/grounded answers.
- **Validation:** unit tests with mocked LLM responses (valid, invalid JSON, timeout); eval script results recorded in the PR.

### 4.7 `document-intelligence`
- **Use when:** working on upload processing, OCR, chunking, embeddings.
- **Instructions:**
  - Pipeline steps and order (AI doc §3.1); each step idempotent and resumable; progress written to `processing_jobs`.
  - Libraries: `pypdfium2`/`pdfplumber`, `python-docx`, Pillow, optional Gemini Free Vision / `pytesseract` (no paid Cloud Vision, **no PyMuPDF**).
  - Per-page quality check → OCR fallback; store confidence, method; never fail the whole file for one page.
  - Unicode normalization for Urdu/Arabic; preserve page numbers; LaTeX for equations.
  - Chunking rules (size, overlap, no chapter crossing, heading path); store `embedding_model`.
  - Validate files by magic bytes; enforce size/page limits; handle encrypted PDFs gracefully.
  - Test fixtures: digital English PDF, scanned Urdu page, handwritten notes photo, Physics page with formulas, .docx.
- **Validation:** fixture tests produce expected page count, non-empty text, sensible topic tree; re-running a job does not duplicate rows.

### 4.8 `rag-and-grounding` (new)
- **Use when:** changing retrieval, AI Teacher answers, citations.
- **Instructions:** hybrid search recipe (vector + keyword + RRF), workspace filter, sufficiency threshold, citation marker format and verification, grounding status rules, answer modes, prompt-injection delimiters, Roman Urdu query expansion.
- **Validation:** retrieval eval (hit rate), cross-workspace leak test (must return zero chunks from other workspaces), citation validity test.

### 4.9 `testing-and-qa`
- **Use when:** writing tests or before finishing any task.
- **Instructions:**
  - Backend: pytest unit tests for services; API tests with httpx; test DB per run; mock LLM providers (no real AI calls in CI).
  - Frontend: Vitest + Testing Library for components; Playwright for key journeys (signup → workspace → upload → ask → test → revision).
  - **Mandatory security tests:** unauthenticated → 401; other user's resource → 404; expired attempt → 409.
  - AI eval scripts run manually/nightly, not on every commit (cost).
  - Acceptance criteria from the roadmap phase must be checked one by one.
- **Validation:** CI green; coverage of new code reported.

### 4.10 `security-and-privacy` (new)
- **Use when:** auth, uploads, file access, personal data, logging.
- **Instructions:** JWT verification via Supabase JWKS; ownership dependency; signed URLs only; file validation; SSRF protections; rate limits; no PII or document text in logs; secret handling; consent and age rules; data deletion flows; audit log events; dependency vulnerability checks.
- **Validation:** checklist in the PR; secret scan passes; security tests pass.

### 4.11 `deployment-and-environments` (new)
- **Use when:** configuring environments, deploying, env vars.
- **Instructions:** `$0` prototype setup (local + free cloud): Vercel Hobby (`frontend/`), Railway Free single `api` service (`backend/`, sleep-on-idle), Supabase Free (Postgres + Auth + Storage), env var list and `.env.example`, deploy order (migrate DB → backend → frontend), health checks, rollback steps.
- **Validation:** health endpoints green; smoke test of login + one API call after deploy.

---

## 5. How Antigravity Should Use the Skills

| Task example | Skills to load |
|---|---|
| "Build the workspace list page" | feature-workflow → frontend-design → api-contract → testing-and-qa |
| "Add endpoint to create workspaces" | feature-workflow → backend-development → database-architecture → api-contract → security-and-privacy → testing-and-qa |
| "Implement PDF ingestion" | feature-workflow → document-intelligence → backend-development → testing-and-qa |
| "Improve AI Teacher answers" | ai-orchestration → rag-and-grounding → testing-and-qa |
| "Deploy backend to Railway" | deployment-and-environments → security-and-privacy |

**Your workflow as the owner (practical):**
1. Start each task by naming the roadmap item, e.g. *"Phase 2, task: workspace CRUD backend. Use the feature-workflow skill."*
2. For bigger tasks use **`/plan`** first, review the plan, then approve.
3. After a mistake is fixed, use **`/learn`** (or ask Antigravity) to add the lesson to the right skill so it isn't repeated.
4. Keep skills short and actionable (SAD §16: "actionable instructions, not just descriptions"); move long reference material into `docs/` and link to it.
5. Review skills at the end of every phase.

---

- **Phase 1 Setup Checklist (MCP & Skills):**
  - [ ] Create GitHub repo; connect GitHub MCP with repo-scoped token
  - [ ] Create Supabase **Free** dev project; connect Supabase MCP (read-only, project-scoped)
  - [ ] Connect Context7 MCP
  - [ ] Confirm Railway Free & Vercel Hobby accounts
  - [ ] (If using Figma) connect Figma MCP to the design file
  - [ ] Write `AGENTS.md` + 2 rules + 11 skills (drafted by Antigravity, reviewed by you)
  - [ ] Dry run: ask Antigravity to plan a tiny task and confirm it loads the correct skills
