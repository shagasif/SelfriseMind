# SelfriseMind — Development Roadmap ($0 Prototype)

**Status:** **Approved ($0 Personal Learning Prototype).** Strictly $0 budget — no paid services, APIs, subscriptions, or upgrades at any stage.
**Principle:** build a **working end-to-end learning loop first** (PRD §12): *Upload → Learn → Test → Evaluate → Revise → Track Progress*. Frontend and backend are developed as **separate apps in parallel tracks**, connected by the API contract.

> **Beginner note:** Each phase ends with a **demo you can click through** and an **exit checklist**. Don't start the next phase until the checklist is green — this prevents half-finished features piling up.

---

## Overview

```mermaid
flowchart LR
    P0["P0 Decisions and Sign-off"] --> P1["P1 Setup, Skills, MCP, Design"]
    P1 --> P2["P2 Foundation: Auth, Profile, Workspaces"]
    P2 --> P3["P3 Materials and Document Intelligence"]
    P3 --> P4["P4 AI Teacher - RAG"]
    P3 --> P5["P5 Assessments, Tests, Evaluation"]
    P4 --> P6["P6 Revision Center and Mastery"]
    P5 --> P6
    P6 --> P7["P7 Study Plan, Analytics, Dashboard"]
    P7 --> P8["P8 Hardening and Closed Beta - MVP LAUNCH"]
    P8 --> P9["P9 Product Phase 2: Voice, Exam Sim, Gamification"]
    P9 --> P10["P10 Product Phase 3: Parents, Expansion"]
```

| Phase | Name | Rough duration (beginner + AI assistant, part-time realistic) |
|---|---|---|
| P0 | Decisions & sign-off | 1 week |
| P1 | Setup, skills, MCP, design | 2–3 weeks |
| P2 | Foundation | 2–3 weeks |
| P3 | Materials & Document Intelligence | 3–4 weeks |
| P4 | AI Teacher | 2–3 weeks |
| P5 | Assessments & Evaluation | 3–4 weeks |
| P6 | Revision Center & Mastery | 2 weeks |
| P7 | Study Plan, Analytics, Dashboard | 2–3 weeks |
| P8 | Hardening & closed beta | 2–3 weeks |
| **MVP total** | | **≈ 5–7 months** |
| P9 | Product Phase 2 | 2–3 months |
| P10 | Product Phase 3 | later |

*(P4 and P5 can overlap once P3 is done. Durations are estimates and depend on your weekly hours.)*

**Track legend:** **BE** = backend (`backend/`) · **FE** = frontend (`frontend/`) · **AI** = agents/prompts (inside backend) · **OPS** = infra/deploy.

---

## P0 — Decisions & Sign-off

- **Objective:** Approve the technical plan so coding starts on a stable foundation.
- **Features:** none (planning).
- **Technical tasks:**
  - Review the 7 planning documents; answer **Decisions Requiring Approval**.
  - Update PRD/SAD to v1.1 with approved changes (only after your OK); move them to `docs/`.
  - Collect **test material**: 3–5 real books/notes you'll use for testing (English digital PDF, scanned Urdu book, Physics/Maths with formulas, handwritten notes, one past paper).
- **Dependencies:** none.
- **Testing requirements:** n/a.
- **Deliverables:** approved decisions list; PRD/SAD v1.1; test material folder (kept out of git if copyrighted).

---

## P1 — Project Setup, Skills, MCP & Design System

- **Objective:** A clean, deployable "hello world" for both apps + AI development workflow ready.
- **Features:** none user-facing (landing page placeholder).
- **Technical tasks:**
  - **OPS:** GitHub repo (monorepo `frontend/`, `backend/`, `docs/`, `.agents/`); branch protection; GitHub Actions CI (lint + tests for each app); Supabase **Free** project (enable `pgvector`); Railway **Free** project with a **single `api` service** (Sleep-on-Idle enabled); Vercel **Hobby** project ($0).
  - **MCP:** connect GitHub, Supabase (read-only), Context7; confirm Railway Free & Vercel Hobby; Figma if used (see `MCP_AND_SKILLS_PLAN.md` §6).
  - **Skills/rules:** write `AGENTS.md`, rules, 11 skills; dry-run.
  - **BE:** initialize FastAPI with `uv`, settings, `/health`, Alembic, Ruff, pytest, Dockerfile, and `BackgroundTasks` skeleton (no Redis, no Celery, no Procrastinate, no 2nd worker).
  - **FE:** initialize Next.js + TypeScript + Tailwind + shadcn/ui; design tokens (brand colours, light/dark), base layout, typography incl. Urdu font; API client generated from backend OpenAPI.
  - **Design:** wireframes/Figma for: auth, onboarding, dashboard, workspace, upload, AI Teacher, test-taking, results, revision, plan, analytics (mobile + desktop).
- **Dependencies:** P0 approvals (stack, hosting, region, job queue).
- **Testing requirements:** CI runs on a pull request; health check passes on Railway; frontend preview loads on Vercel; frontend calls backend `/health` across domains (CORS works).
- **Deliverables:** repo + CI; both apps deployed to dev; skills & MCP working; design system + key screen designs approved.

---

## P2 — Foundation: Auth, Profile, Workspaces, Isolation

- **Objective:** A learner can sign up, complete a profile, and manage isolated workspaces.
- **Features:** sign up / login (email, Google), password reset, onboarding (profile, language, age group, consents), workspace create/list/edit/archive/delete, workspace settings, app shell + navigation (9 sections from PRD §6, with "coming soon" placeholders).
- **Technical tasks:**
  - **BE:** migrations for `users`, `user_profiles`, `user_consents`, `subjects` (seed featured), `workspaces`, `workspace_settings`, `audit_logs`, `processing_jobs`, `usage_counters`, `ai_runs`; JWT verification (Supabase JWKS); `get_current_user`, `get_workspace_context`; endpoints §2–§5 of API spec; RLS deny-by-default on all tables; rate limiting; standard error format; request IDs.
  - **FE:** Supabase auth screens + session handling; onboarding wizard; workspace list/create/edit; settings page; protected routes; global error/loading patterns; generated API types.
  - **OPS:** Supabase Auth email templates + Google OAuth; env vars on Railway/Vercel.
- **Dependencies:** P1.
- **Testing requirements:** unit + API tests; **isolation tests** (user B → 404 on user A workspace); token expiry handling; Playwright: signup → onboarding → create workspace; mobile layout check.
- **Deliverables:** deployed dev app where real users can register and create workspaces; isolation test suite in CI.
- **Exit criteria:** all API tests green, no direct DB access from browser possible (verified), you can demo the flow on your phone.

---

## P3 — Learning Materials & Document Intelligence

- **Objective:** Upload a book and get it processed into pages, topics and searchable chunks.
- **Features:** upload (PDF, DOCX, images; handwritten = best effort), learning vs test-reference categories, processing progress screen, retry, subject suggestion + confirmation, topic tree view/edit/confirm, page viewer with extracted text + confidence, text correction, document search, material delete.
- **Technical tasks:**
  - **BE:** migrations for `materials`, `document_pages`, `topics`, `topic_sources`, `document_chunks` (`pgvector` + HNSW + `tsvector`); signed upload/download URLs; upload-complete validation; **10 MB / 100 pages / 5 files per workspace** limits; in-process `BackgroundTasks` + `processing_jobs` retry endpoints; API spec §6–§7.
  - **AI:** Document Intelligence pipeline (validate → extract → free OCR best-effort → clean → structure → map → classify → chunk → embed); Subject Classification Agent; LLM Gateway v1 (optional Gemini Free / Groq Free / local Ollama, retries on `429`, **no paid fallback**); hybrid search function.
  - **FE:** upload flow with drag-drop + mobile camera/file picker; progress UI polling jobs; subject confirmation dialog; topic tree editor; page viewer (PDF preview + text side-by-side, RTL-aware); search page.
  - **OPS:** Supabase Storage bucket policies (private, 1 GB free limit).
- **Dependencies:** P2; approvals for OCR provider, embedding model, file limits, PDF library licence.
- **Testing requirements:** fixture tests for each file type (incl. scanned Urdu, formulas, handwriting); re-run job → no duplicates; large file (near limit) completes; corrupted/encrypted PDF fails gracefully; retrieval hit-rate eval on test books; cross-workspace search leak test; cost per 100 pages measured.
- **Deliverables:** your real test books processed with acceptable quality; measured OCR quality and cost report.
- **Exit criteria:** ≥ 90% of pages on digital PDFs and acceptable quality on scanned Urdu sample (judged by you); topic tree usable after minor edits.

---

## P4 — AI Teacher (Source-Grounded RAG)

- **Objective:** Learners can learn from their own book with cited, honest answers.
- **Features:** conversations per workspace, streaming answers, learning actions (Ask Your Book, Explain This Page, Teach Me Again, Explain With Examples, Simplify This Topic, Test My Understanding — basic), citations with page links, grounded/general badges, answer mode setting, English/Urdu/Roman Urdu explanations, feedback thumbs, quotas.
- **Technical tasks:**
  - **BE:** migrations `conversations`, `messages`, `message_citations`; SSE endpoint; conversation history + summaries; usage quota enforcement.
  - **AI:** Teaching Agent (query rewrite, retrieval, sufficiency check, prompts per action, citation verification); prompt-injection guard; safety/age prompts; eval set for Q&A.
  - **FE:** chat UI (Markdown + KaTeX + RTL), action buttons, citation chips opening page viewer, "Explain This Page" from the page viewer, conversation list, quota display, error/retry states.
- **Dependencies:** P3 (chunks + retrieval).
- **Testing requirements:** grounded answer eval (≥ target correctness/citation validity), "not in book" questions correctly flagged, Roman Urdu queries retrieve correct pages, prompt-injection test document, isolation test, streaming disconnect handling, latency (first token < ~3 s target).
- **Deliverables:** working AI Teacher on your test books; eval report.

---

## P5a — Core Extensible Activity Engine, Test Patterns & Quarters

- **Objective:** Extensible activity generation, configurable test patterns, quarterly preparation, and reliable evaluation with full history.
- **Features:** Activity Type Registry (open `activity_type` + `payload` + `evaluation_strategy`), flexible 6-level generation scope (`concept`, `topic`, `chapter`, `multi_chapter`, `complete_book`, `quarter`), Book → Chapter hub, configurable **Quarterly Preparation** (`study_quarters`), initial diagnostic, core formats (`mcq` with shuffled options, `short`, `long`, `fill_blank`, `true_false`), configurable `test_patterns` from uploaded past papers (e.g. `25 MCQ / 15 Short / 3 Long = 100`), learner-chosen or AI-suggested quantity with coverage & anti-repetition checks, test-taking UI with autosave and server timer, deterministic + rubric-based AI evaluation with partial marks, retakes with history, dispute flag, "Test My Understanding" full support.
- **Technical tasks:**
  - **BE:** additive, backward-compatible migrations for `test_patterns`, `study_quarters`, `study_quarter_topics`, `assessments` (`scope_type`, `quarter_id`, `quarterly`), `questions` (`activity_type`, `payload`, `evaluation_strategy`, `scoring_rules` preserving `question_type`), `question_options`, `question_sources`, `answer_keys`, `test_attempts` (`option_order`), `submitted_answers` (`answer_payload`), `answer_evaluations`, `topic_mastery`; API spec §9; answer keys never serialized before submission; deadline enforcement; idempotent submit.
  - **AI:** Activity Registry + Question Generation (structured, cited, verified answer keys, de-dup, coverage reporting); Assessment Agent (diagnostic sampling); Evaluation Agent (deterministic objective grading + rubric-based written grading + confidence); Test Pattern Agent; mastery calculation.
  - **FE:** Book → Chapter hub, Quarter configurator, activity/test builder (scope, format selector, quantity, pattern), generation progress, test-taking screen (timer, navigation, autosave, mobile-friendly), results page (per-question feedback, topic breakdown, compare with previous attempt), history list, dispute dialog.
- **Dependencies:** P3 (topics/chunks); P4 optional (shared LLM gateway, retrieval already built).
- **Testing requirements:** backward-compatibility migration tests; answer keys never leaked; MCQ grading & option shuffling 100% deterministic; written-answer agreement with manual marks on ≥ 50 sample answers (target ≥ 85% within ±1 mark); timer expiry; double-submit; retake keeps history; question validity rate ≥ 90%.
- **Deliverables:** extensible core activity & test engine; evaluation quality report.

---

## P5b — Subject-Aware Recommender & Specialized Activity Formats

- **Objective:** Subject-aware activity recommendations and specialized format packs without modifying core assessment tables.
- **Features:** Subject/content/reference analyzer recommending relevant formats (with reasons) while warning on unsuitable manual selections; chapter vocabulary (`vocabulary_items`); specialized formats (`vocab_meaning`, `bilingual_recall`, `flashcard` kept separate from exam mastery, `matching`, `translation`, `grammar`, `give_reasons`, `numerical`, `definitions_differences`, `sequence_ordering`, `case_application`, `diagram_labeling`); incremental multi-format generation on existing chapters/topics.
- **Technical tasks:**
  - **BE:** additive migration for `vocabulary_items`; Activity Recommender service + `GET .../activities/recommendations`; format-specific deterministic evaluators (`pair_check`, `order_check`, `normalized_text`) and flashcard self-rating persistence (excluded from `topic_mastery`).
  - **AI:** Subject-Aware Recommender + format-specific generators with suitability warnings.
  - **FE:** Recommended-vs-all format picker with suitability warnings, specialized renderers per `interaction_model`, chapter vocabulary view, flashcard flip & self-rate UI.
- **Dependencies:** P5a.
- **Testing requirements:** irrelevant format warnings verified (e.g., numericals on grammar chapter); flashcard self-ratings do not alter `topic_mastery`; deterministic pair/order/blank grading 100% accurate.
- **Deliverables:** full subject-aware multi-format activity suite.

---

## P6 — Revision Center & Mastery Tracking

- **Objective:** Weaknesses automatically become a revision queue that learners can work through (`Learn → Practice → Evaluate → Revise → Practice Again`).
- **Features:** automatic revision items (incorrect, partial, `weak_vocabulary`, weak topic/chapter, concept), statuses (New / Needs Practice / In Progress / Completed), review mistake + explanation, Ask AI Teacher about a mistake, practice new questions in recommended/chosen formats on same concept, topic retest, mark "Done" / "I'm Confident", revision history, automatic reopen on repeated weakness, spaced review dates.
- **Technical tasks:**
  - **BE:** migrations `revision_items`, `revision_events`; event handler for `attempt.evaluated`; de-dup/reopen logic; API spec §10.
  - **AI:** Revision & Recovery rules; practice generation via Question Generation; teacher context pre-loading.
  - **FE:** Revision Center list with filters and counts, item detail page, practice flow (reuses test UI), history tab.
- **Dependencies:** P5 (evaluations), P4 (ask teacher).
- **Testing requirements:** no duplicate active items for the same concept; completed item reopens on new mistake; history preserved; practice pass auto-completes; event processing retried on failure.
- **Deliverables:** complete Upload → Learn → Test → Evaluate → Revise loop.

---

## P7 — Study Plan, Analytics & Dashboard

- **Objective:** Personalized plan + clear progress picture + useful home dashboard.
- **Features:** plan generation from goals/time/diagnostic/weaknesses, daily & weekly views, next-topic recommendation, task complete/skip/reschedule, planned vs completed, regenerate plan (versioned); analytics: overall & chapter progress, latest score, score history chart, topic mastery, study time, completed/pending topics, weak areas, revision progress, consistency; dashboard: workspaces, today's plan, continue learning, upcoming revision, recent results.
- **Technical tasks:**
  - **BE:** migrations `study_plans`, `study_tasks`, `learning_sessions`, `learning_events`, `analytics_daily_snapshots`; heartbeat endpoint; nightly + event-driven snapshot jobs; API spec §4, §11, §12.
  - **AI:** Study Planner (deterministic scheduler + LLM rationale); Learning Analytics (SQL + optional insight text).
  - **FE:** plan calendar/list (mobile-friendly), task actions, analytics charts (Recharts), dashboard widgets, empty states guiding new users through the journey (PRD §7).
- **Dependencies:** P5, P6.
- **Testing requirements:** plan never overbooks a day beyond daily minutes; respects study days and target date; regeneration preserves user-modified tasks; analytics numbers match raw data (SQL verification tests); heartbeat can't be abused for other users' workspaces.
- **Deliverables:** feature-complete MVP (all 13 PRD MVP items).

---

## P8 — Hardening & Personal Prototype Launch ($0)

- **Objective:** Stable, secure, $0 personal learning prototype ready for self-use and portfolio/demo testing.
- **Features:** free-tier usage quotas visible, minimal admin job retry view, account/material deletion + purge, Terms/Privacy draft pages.
- **Technical tasks:**
  - **OPS:** Verify Supabase Free manual backup/export routine, Railway Free sleep/wake behavior, Vercel Hobby preview/prod domain, GitHub Actions CI green. (**No paid plans, no Sentry, no paid alerts.**)
  - **Security review:** OWASP API checklist, dependency audit, secret scan, storage access test, rate-limit test.
  - **Performance:** page load on mobile; API latency; HNSW tuning.
  - **AI quality gate:** run eval sets using free-tier/local models; fix regressions.
- **Dependencies:** P7.
- **Testing requirements:** full Playwright journey on deployed free-tier env; security/isolation tests; manual backup/restore test.
- **Deliverables:** **Personal Learning Prototype live ($0/month)**; eval summary; Phase 2 backlog.

---

## P9 — Product Phase 2: Advanced Learning

- **Objective:** Deliver PRD Phase 2 features based on beta feedback.
- **Features:** Voice AI Teacher (push-to-talk STT/TTS, Urdu voices), Exam Simulation, Surprise Tests, advanced Test Pattern analysis + internet pattern retrieval with sources/dates, dynamic study-plan adjustments, gamification (points, badges, streaks, weekly challenges, revision achievements), advanced analytics, Urdu UI (RTL) and expanded languages, URL ingestion (if deferred), reminders/notifications, adaptive diagnostic, data export.
- **Technical tasks:** voice endpoints + `voice_interactions`; Voice Agent incl. Roman Urdu → Urdu transliteration; web-search tool with domain allowlist; gamification tables + rules (meaningful actions only); planner auto-replan triggers; next-intl RTL; notification provider.
- **Dependencies:** P8 live; provider decisions for voice and search; monetization decision (G-01).
- **Testing requirements:** Urdu STT/TTS quality tests with native speakers; exam timer under load; gamification can't be farmed by low-value actions; internet sources always shown with dates.
- **Deliverables:** Phase 2 release.

---

## P10 — Product Phase 3: Expansion

- **Features:** Parent Dashboard (parent role, linking, consented visibility), teacher role + configurable rubrics, advanced speaking/pronunciation practice, real-time voice, additional agents, external educational integrations, advanced recommendations, wider markets/languages, PWA/offline improvements.
- **Dependencies:** role-based access model extension (`users.role` + relationship tables), privacy review for parent access.
- **Deliverables:** per feature, planned after Phase 2 metrics.

---

## Cross-Phase Coordination Rules (Frontend ↔ Backend)

1. **Contract first:** each feature begins by agreeing the endpoints in `API_SPECIFICATION.md` → backend implements with mocked AI → frontend builds against generated types (can use mock responses until the backend is ready).
2. **Definition of Done (every task):** code + tests + updated docs + deployed to dev + plain-language summary.
3. **Every phase ends with a demo** on dev, on desktop and phone.
4. **No feature is "done" without isolation tests** if it touches workspace data.
5. **AI cost check at the end of each AI phase** (cost per learner per day).
6. **Weekly checkpoint:** what was done, what's blocked, decisions needed.

---

## APPROVED ARCHITECTURAL DECISIONS ($0 PROTOTYPE)

1. **Phase split:** Voice (incl. Voice Q&A), Gamification, strict timed Exam Simulation, and Surprise Tests remain postponed to Phase 2 (P9). MVP (P5a/P5b) covers Diagnostic, Practice (extensible subject-aware formats), Chapter, Multi-Chapter, Complete Book, Configurable Quarters, and Configurable Test Patterns.
2. **12 logical agents:** Keep all 12 as modular Python components inside one FastAPI backend (basic Test Pattern in MVP), **not** separate services.
3. **Background jobs:** Single FastAPI backend with **in-process `BackgroundTasks` + `processing_jobs` retry handling** (no Redis, Celery, Procrastinate, or 2nd worker).
4. **AI providers:** **Strictly $0 — no OpenAI or paid AI fallback.** Gemini Free Tier is optional (with Groq Free / local Ollama as $0 alternatives); simplify or postpone features if free limits are exceeded.
5. **Agent framework:** Plain Python orchestrator + PydanticAI.
6. **OCR & PDF libraries:** `pypdfium2` + `pdfplumber` + `python-docx` (permissive open-source); best-effort free OCR (optional Gemini Free Vision / `pytesseract`); no paid Cloud Vision, no AGPL PyMuPDF.
7. **Embeddings & RAG:** `pgvector` + hybrid search with `gemini-embedding-001` (768-dim, free tier) or local Ollama embeddings.
8. **Hosting:** **Vercel Hobby ($0, non-commercial)** + **Railway Free ($0, single `api` service, sleep-on-idle)** + **Supabase Free ($0)**.
9. **Repo structure:** One monorepo with separate `frontend/` and `backend/` apps.
10. **Database design:** Unified `assessments` table; `answer_keys` separated; FastAPI `WorkspaceContext` authorization (primary) + RLS deny-by-default; 24h material / 30d account purge.
11. **Upload method:** Direct-to-storage 3-step signed URLs.
12. **Business & upload rules:** **10 MB / 100 pages per file, 5 files per workspace**, syllabus-first topic hierarchy, `mixed_labeled` default answer mode, conservative free-tier quotas, no billing/paid plans.
13. **Prototype scope & privacy:** Personal learning prototype (not a commercial or public student-data platform); formal legal review required before any public/minor launch.
14. **MVP language & inputs:** English UI with `dir="auto"` RTL AI output; URL ingestion deferred to Phase 2; handwritten notes best-effort.
15. **Disputes & rubrics:** Learner dispute flag in MVP; teacher rubrics in Phase 3.
16. **MCP & skills:** Free core MCPs (GitHub, Supabase dev read-only, Context7, Chrome DevTools, Railway, Vercel, optional Figma; no Sentry) + 11 `SKILL.md` files.
