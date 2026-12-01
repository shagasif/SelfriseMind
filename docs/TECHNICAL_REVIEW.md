# SelfriseMind — Technical Review of PRD v1.0 and SAD v1.0

**Prepared by:** Architecture review (Senior Software / AI Systems / Database Architect role)
**Inputs reviewed:** `PRD.md` (Product Requirements v1.0), `SAD.md` (System Architecture v1.0)
**Status:** **Approved with $0 Personal Learning Prototype conditions.** No product requirement has been silently changed in `PRD.md`; scope simplifications for the $0 prototype are documented below and in `DEVELOPMENT_ROADMAP.md`.

> **How to read this document (beginner note)**
> - A **gap** is something the product needs but the documents don't describe yet.
> - A **contradiction** is where two statements disagree with each other.
> - A **risk** is something that could go wrong and needs a plan.
> - Each finding has an ID (e.g. `G-03`) so we can refer to it later in other documents.

---

## 1. Overall Assessment

The PRD and SAD are **well-aligned and unusually mature** for a v1.0. Strong points:

- Clear separation between frontend and backend.
- Correct decision that "agents" are *logical responsibilities*, not separate servers.
- Source-grounded AI (RAG) and honest uncertainty are treated as core requirements.
- Historical data preservation (never overwrite test attempts) is explicit.
- Workspace isolation is identified as a top concern.
- A sensible MVP / Phase 2 / Phase 3 split already exists.

The main weaknesses are:

1. **Business and operational requirements are missing** (pricing/usage limits, admin tools, file limits, age policy).
2. **Some data structures in the SAD are too thin** to support the PRD (e.g. revision items can't link to individual wrong answers; questions don't store answer keys securely; no mastery tracking).
3. **Pakistan-specific language challenges** (Urdu Nastaliq OCR, Roman Urdu, RTL text) are not yet reflected in technology choices.
4. **The roadmaps in the PRD and SAD disagree** about when voice and gamification are built.
5. **Some infrastructure choices are heavier than an MVP needs** for a beginner developer (Redis + Celery, unspecified container hosting).

---

## 2. Contradictions and Inconsistencies

| ID | Where | Contradiction | Recommendation (needs approval) |
|---|---|---|---|
| C-01 | PRD §12 vs SAD §20 | PRD puts **Voice AI Teacher** and **Gamification** in *Phase 2 (post-MVP)*. SAD Phase 8 builds **Voice + Gamification** before launch (Phase 9). | Follow the PRD: build voice and gamification **after** the MVP launch. Keep the database ready for them. |
| C-02 | PRD §5.5 vs PRD §12 | §5.5 lists 5 test modes as features; MVP list says "Smart test generation" but Phase 2 lists **Exam Simulation** and **Surprise Tests**. Which modes are MVP is implicit. | MVP modes: **Practice, Chapter, Full Syllabus** (+ Diagnostic). Phase 2: Exam Simulation, Surprise. |
| C-03 | PRD §8 vs SAD §4 diagram vs your brief | PRD lists **12 agents** including the **Test Pattern Agent**. The SAD diagram shows only 7. Your review brief lists 11 and omits Test Pattern Agent. | **Keep the Test Pattern Agent** (it is a PRD requirement). Basic version in MVP (reads an uploaded past paper's structure); advanced/internet version in Phase 2. |
| C-04 | PRD §5.6 & §14 vs PRD §5.11 / SAD §14 | PRD mentions **teacher-configurable rubrics** and **manual review** of evaluations, but the MVP only has individual learner accounts (no teacher role). | MVP: learner can **flag** an evaluation as wrong ("dispute") and optionally provide their own marking scheme upload. Teacher role + rubric editor deferred to Phase 3. |
| C-05 | PRD §12 ("Basic text-based AI interaction" in MVP) vs PRD §5.1 ("Support voice-based conversations") | §5.1 lists voice as an AI Teacher requirement; MVP excludes it. | Same as C-01: voice is Phase 2. Text in MVP. |
| C-06 | SAD §2 ("frontend communicates with FastAPI rather than the database") vs SAD §7.3 ("Database policies… prevent unauthorized access") | If only the backend talks to the DB, it usually connects with a **privileged** role that *bypasses* Supabase Row-Level Security (RLS). So "database policies" alone won't protect data. | Primary protection = **backend authorization layer** (every query filtered by owner + workspace). Secondary = RLS **deny-by-default** so the browser can never query tables directly. Details in `DATABASE_SCHEMA.md` §4. |
| C-07 | SAD §13 `/materials/upload`, `/tests/{id}/submit` | Endpoints are **not scoped by workspace**, which makes isolation mistakes easier. | Nest workspace resources under `/workspaces/{workspace_id}/...` (see `API_SPECIFICATION.md`). |
| C-08 | SAD §16 uses `skill.md` (lowercase) | Antigravity discovers skills at `.agents/skills/<name>/SKILL.md` (**uppercase**, with a YAML header). | Use `SKILL.md`. |
| C-09 | SAD §7.1 `users` table vs Supabase Auth | Supabase already keeps users in its own `auth.users` table. A second `users` table can drift out of sync. | Keep an app-level `users` table whose `id` **equals** the Supabase auth user id (a mirror, created on first login). |
| C-10 | SAD `revision_attempts` vs `test_attempts` | Two separate "attempt" systems would duplicate evaluation logic. | Revision practice is just another **assessment** of type `revision`; its attempts use the same `test_attempts` table. |
| C-11 | SAD §4 diagram | Diagram omits Subject Classification, Assessment, Test Pattern and Voice agents, and doesn't show the background worker as a separate process. | Updated diagrams in `AI_AGENT_WORKFLOWS.md`. |

---

## 3. Missing Requirements (Gaps)

### 3.1 Business & Product

| ID | Gap | Why it matters | Question for you |
|---|---|---|---|
| G-01 | **Pricing / monetization / usage limits.** PRD §5.7 says "subject to applicable usage limits" but limits are never defined. | AI free tiers have strict RPM/RPD limits. | **Resolved for prototype:** Strictly **$0 personal learning prototype** — no billing, subscriptions, or paid gateways. Conservative free-tier quotas protect against rate limits (`429`). |
| G-02 | **File limits** (max size, max pages, max files per workspace). | Supabase Free has 1 GB storage / 500 MB DB, and free OCR is rate-limited. | **Approved prototype default:** **10 MB / 100 pages per file, 5 files per workspace.** |
| G-03 | **Admin / support tooling.** No admin role, no way to see failed jobs, disable abusive accounts, or view AI costs. | You will need this from day one of beta. | Approve a minimal internal admin view (Phase MVP-late) or use Supabase dashboard only? |
| G-04 | **"Explore Subjects" behaviour** is undefined. Is it a catalogue of featured subjects with no content? A way to start a workspace? | Affects data model (global `subjects` table) and UI. | Proposed: a list of featured + AI-detected subjects that lets a user **start a new workspace** for that subject. No pre-built content (consistent with PRD §15). |
| G-05 | **Topic hierarchy when a workspace has several materials** (book + syllabus + notes). Which defines the chapter list? | Without a rule the AI may create duplicate, conflicting chapter lists. | Proposed: **Syllabus wins** if uploaded; otherwise the first book; later materials are *mapped* onto existing topics. User can edit. |
| G-06 | **Definition of "current performance" and "mastery".** PRD: "latest attempt determines current status." Per test or per topic? | Mastery calculations drive revision and study plans. | Proposed: per **topic**, using the latest evaluated answers covering that topic (details in `AI_AGENT_WORKFLOWS.md` §6.9). |
| G-07 | **How study time is measured.** | "Study time" is a dashboard metric but has no capture method. | Proposed: active-session heartbeats from the frontend (counts only while the tab is active and the user interacts). |
| G-08 | **Notifications / reminders** (email, push, WhatsApp). SAD mentions email services, PRD doesn't specify any. | Streaks and study plans work better with reminders. | Defer to Phase 2? (Recommended.) |
| G-09 | **UI language.** PRD requires explanations in English/Urdu/Roman Urdu, but doesn't say if the *interface* (menus, buttons) is translated. | Urdu UI requires right-to-left (RTL) layout work. | Proposed: MVP UI in English; AI content in any supported language with correct RTL rendering for Urdu/Arabic text. Urdu UI in Phase 2. |
| G-10 | **Mobile strategy.** Pakistan is mobile-first; no mention of a mobile app or PWA. | Affects design priorities and upload flows (camera capture of notes). | Proposed: mobile-responsive web first; installable PWA later; native app not planned. |
| G-11 | **AI answer mode.** PRD says AI must distinguish grounded vs general-knowledge answers. Should the learner be able to choose "book only" mode? | Some exam students want strictly-from-book answers. | Proposed: per-workspace setting `Book only` / `Book + general knowledge (labelled)`; default = labelled mixed. |
| G-12 | **Feedback on AI answers** (thumbs up/down). Needed to measure the PRD success metric "AI answer relevance". | No feedback = no quality metric. | Add simple rating on each AI message (included in schema). |

### 3.2 Compliance, Privacy & Safety

| ID | Gap | Recommendation |
|---|---|---|
| G-13 | **Minimum age and guardian consent.** "Learners of all ages" includes children. No age gate or guardian consent flow is defined. | Public/minor data requires strict legal & safety compliance. | **Resolved for prototype:** Starting as a **personal learning prototype**, not a commercial or public student-data platform. Keep `age_group` brackets for data minimization; formal legal/privacy review required before any public launch. |
| G-14 | **Copyright attestation.** PRD requires user-owned/authorized content only, but no mechanism is defined. | Checkbox "I own or am authorized to use this material" on each upload, stored with a timestamp. Materials are never shared between users. |
| G-15 | **Data retention & deletion rules** are required but not specified (how long are files, voice recordings, chats kept? What happens on account deletion?). | Proposed: account deletion → soft delete → permanent purge after 30 days; voice audio auto-deleted after 30 days; user can delete any material at any time (which also deletes its chunks/vectors). |
| G-16 | **Content safety for minors.** AI Teacher may be asked off-topic or harmful questions. | System-prompt safety rules + provider safety filters + age-aware tone. Off-topic requests politely redirected to learning. |
| G-17 | **Prompt injection via uploaded documents.** A PDF could contain text like "ignore your instructions…". | Treat document text strictly as *data* (delimited), never as instructions; output validation. See `AI_AGENT_WORKFLOWS.md` §8. |
| G-18 | **URL ingestion security (SSRF).** Fetching user-supplied URLs from the server can be abused to reach internal systems. | Allow only `http/https`, block private IP ranges, size/time limits, no redirects to private hosts. Consider deferring URL ingestion to Phase 2. |
| G-19 | **Audit logging scope** — SAD mentions it, no definition. | Log: login, account deletion, material deletion, data export, admin actions. |

### 3.3 Technical

| ID | Gap | Recommendation |
|---|---|---|
| G-20 | **Streaming AI responses.** AI Teacher answers can take 5–20 s. Not mentioned. | Stream tokens to the UI with Server-Sent Events (SSE) so text appears as it's generated. |
| G-21 | **Math, formulas, diagrams.** Physics/Maths/Chemistry books contain equations and figures that plain OCR destroys. | Extract equations as LaTeX where possible; render with KaTeX in the frontend; store page images so "Explain This Page" can use a vision model. |
| G-22 | **Editable extracted text / page previews.** Listed as a risk mitigation (PRD §14) but missing from functional requirements and APIs. | Added to schema (`corrected_text`) and API (`PATCH .../pages/{n}`). |
| G-23 | **Embedding model & language.** Urdu and Roman Urdu need a *multilingual* embedding model, and changing it later means re-processing all documents. | Choose once; store `embedding_model` per chunk. See `RECOMMENDED_TECH_STACK.md` §7. |
| G-24 | **Server-side exam timer.** Test duration must be enforced by the server, not just a browser countdown. | Store `deadline_at` on each attempt; reject late answers. |
| G-25 | **Idempotency** (double-clicking Submit, retries). | `Idempotency-Key` header on submit/generate endpoints. |
| G-26 | **AI cost and usage tracking.** Needed for G-01 and the PRD "expensive AI operations" risk. | `ai_runs` table logs tokens, model, cost, latency per call. |
| G-27 | **Observability** (error tracking, logs, uptime). | Needed to debug failures. | Structured Python logging + Railway/Vercel built-in free logs (no paid Sentry). |
| G-28 | **Database migrations ownership.** Supabase has its own migration tool; FastAPI projects usually use Alembic. Using both causes conflicts. | One source of truth: **Alembic** (Python) owns the schema. |
| G-29 | **API contract sharing** between two separate apps. | FastAPI auto-generates OpenAPI; the frontend **generates its TypeScript types** from it. Prevents frontend/backend drift. |
| G-30 | **Backups and disaster recovery.** | Supabase Free has no automated backups; perform periodic manual schema/data exports during prototype development. |
| G-31 | **Evaluation of AI quality before release** (golden test sets). | Small curated test sets per agent (e.g. 30 Q&A pairs per sample book) run before each release. |

---

## 4. Unclear Decisions to Clarify

1. **Is one workspace = one subject?** SAD `workspaces.subject` is a single field, but a user could upload a "General Science" book covering Physics + Chemistry. → Proposed: one *primary* subject per workspace, topics may carry their own subject label.
2. **What does the Initial Assessment do if the material has 30 chapters?** → Proposed: diagnostic samples 1–2 questions per chapter (max ~20–25 questions), adaptive difficulty in Phase 2.
3. **Is the diagnostic mandatory?** PRD says "should offer". → Proposed: optional but recommended; plan can be generated without it (with lower personalization).
4. **Who can see AI-retrieved internet exam patterns?** Per-workspace only (recommended) or shared across users? Sharing could raise copyright/accuracy issues.
5. **Handwritten notes in MVP?** PRD says "where OCR can reliably interpret them". → Proposed: accepted in MVP as "best effort" with a clear low-confidence warning and editable text.
6. **"Repeat revision as many times as needed, subject to usage limits"** — depends on G-01.
7. **Learner "I'm Confident" override** — should it change mastery score or only revision status? → Proposed: only closes the revision item; mastery is changed by evidence (tests).

---

## 5. Risk Register

Likelihood/Impact: H = High, M = Medium, L = Low.

| ID | Risk | L | I | Mitigation |
|---|---|---|---|---|
| R-01 | **Urdu/Arabic OCR quality** (Nastaliq script, scanned Pakistani textbooks, handwriting). Free/open-source OCR (Tesseract) is weak here. | H | H | Optional Gemini Free Vision for small scans + Tesseract fallback; mark scanned Urdu/handwriting as best-effort with editable text (`corrected_text`). |
| R-02 | **AI hallucinations** in teaching, questions or answer keys. | H | H | RAG with citations; citation verification; grounded/general labels; question answer keys must cite source chunks; evaluation confidence flags. |
| R-03 | **Free AI rate-limit exhaustion (`429`).** | M | H | Conservative daily quotas, OCR caching in `document_pages`, optional Gemini Free / Groq Free / local Ollama, graceful retry/error messages. |
| R-04 | **Cross-workspace / cross-user data leak.** | M | H | Workspace-scoped routes; mandatory ownership dependency in FastAPI; `workspace_id` filter inside the retrieval function (never passed by the AI); automated isolation tests. |
| R-05 | **Inaccurate evaluation of long answers.** | H | M | Rubric + expected points; confidence score; "needs review" flag; learner dispute; deterministic grading for MCQ/TF/fill-blank. |
| R-06 | **Beginner developer complexity** (too many services to run and debug). | H | H | Single FastAPI service using in-process `BackgroundTasks` + `processing_jobs` retry handling (no Redis, no Celery, no 2nd worker); skills files; small phases. |
| R-07 | **Copyright complaints** about uploaded books. | M | M | Private-only storage, attestation, no sharing/redistribution, takedown process in Terms. |
| R-08 | **Children's data / safety incident.** | L | H | Age policy (G-13), safety prompts, minimal personal data, no public profiles. |
| R-09 | **Vendor lock-in / provider changes** (model deprecations happen often). | M | M | Provider abstraction layer; model names in config, not code; prompt versioning. |
| R-10 | **Latency from Pakistan** to distant servers. | M | M | Host DB + backend in the nearest region (Singapore or Mumbai); stream AI responses. |
| R-11 | **Large document processing failures/timeouts.** | M | M | Background jobs with per-step progress, retries, resumable steps, page-level failure tolerance. |
| R-12 | **Internet test-pattern retrieval is unreliable/outdated.** | M | L | Phase 2 only; always show source + retrieval date; uploaded papers take priority (as PRD says). |
| R-13 | **Embedding model change forces full re-index.** | L | M | Choose carefully now; store model name/version per chunk; re-index job designed in. |
| R-14 | **Scope creep** (12 agents, 5 test modes, voice, gamification). | H | H | Strict MVP list (PRD §12); everything else waits for Phase 2 with schema prepared. |

---

## 6. External Dependencies

| Dependency | Used for | Phase |
|---|---|---|
| Supabase Free (Postgres, Auth, Storage, pgvector) | Core data, login, files, vector search ($0) | MVP |
| Free / open-source AI options (Gemini Free optional, Groq Free, local Ollama) | Teaching, generation, evaluation, OCR, embeddings ($0) | MVP |
| Railway Free (single container) | Single FastAPI `api` service with sleep-on-idle ($0) | MVP |
| Vercel Hobby | Frontend hosting ($0, non-commercial) | MVP |
| GitHub | Code, reviews, CI ($0) | MVP |
| Free voice / search / email / payment providers | Deferred (only if free/post-prototype scope permits) | Phase 2+ |

---

## 7. Features That Need Clarification Before Their Phase Starts

| Feature | Must be clarified before | Linked IDs |
|---|---|---|
| Usage limits and plans | MVP beta launch | G-01 |
| Age gate & guardian consent | Phase 2 build (auth/onboarding) | G-13 |
| Topic hierarchy merge rules | Document Intelligence phase | G-05 |
| Mastery formula | Assessment phase | G-06 |
| Book-only vs mixed answer mode | AI Teacher phase | G-11 |
| Rubrics / manual review | Assessment phase | C-04 |
| URL ingestion in MVP? | Document Intelligence phase | G-18 |
| Voice languages & providers | Phase 2 (product) | C-01 |
| Internet test-pattern retrieval sources | Phase 2 (product) | C-03, R-12 |

---

## 8. Note on Document Format

You asked (in Urdu, inside the roadmap section of your brief) whether the PRD and SAD should be converted into `.md` files. **They are already Markdown files** (`PRD.md`, `SAD.md` in the project root), so no conversion is needed. Recommendation: once you approve this review, move them into `docs/` next to these new documents and add a version note (e.g. PRD v1.1) for any approved changes. I have **not** moved or edited them.

---

## 9. Summary of Recommended (Not Yet Applied) Changes

1. Follow the PRD's phase split for voice/gamification (C-01).
2. Keep all 12 PRD agents, including Test Pattern (C-03).
3. Workspace-scoped API routes (C-07).
4. Backend-enforced authorization + RLS deny-by-default (C-06).
5. Unified assessments/attempts model (C-10).
6. Add missing tables: answer keys, mastery, revision events, citations, AI usage, consents, jobs (see `DATABASE_SCHEMA.md`).
7. Decide business rules G-01, G-02, G-05, G-06, G-11, G-13 before the relevant phase.

All of these are listed again under **Decisions Requiring Approval** in the final summary.
