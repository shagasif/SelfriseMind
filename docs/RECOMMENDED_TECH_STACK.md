# SelfriseMind — Recommended Technology Stack ($0 Prototype)

**Status:** **Approved ($0 Personal Learning Prototype).**
Strictly **$0 budget** — no paid services, APIs, subscriptions, or upgrades at any stage.

> **Beginner note:** A "stack" is the set of tools the app is built with. For SelfriseMind's personal learning prototype, the guiding rule is:
> **stay 100% free ($0), use as few moving parts as possible, keep everything in one simple FastAPI backend, and simplify or postpone any feature that cannot run reliably for free.**

---

## 0. Summary Table

| Layer | SAD proposal | Approved $0 Prototype Choice | Verdict |
|---|---|---|---|
| Frontend | Next.js + React + TypeScript + Tailwind | **Keep.** Add shadcn/ui, TanStack Query, generated API types | ✅ Keep |
| Backend | Python + FastAPI | **Keep.** Single modular monolith (`api` only) + SQLAlchemy 2 + Alembic + Pydantic v2, `uv` | ✅ Keep |
| Database | PostgreSQL (Supabase) | **Supabase Free ($0)** — 500 MB DB, pauses after 7 days inactivity | ✅ Free Tier |
| Vector search | pgvector | **Keep** (same Postgres DB, HNSW index, hybrid search) | ✅ Keep |
| Auth | Supabase Auth | **Keep Free Tier** (email + Google sign-in; JWT verified by FastAPI; 50k MAU free) | ✅ Free Tier |
| File storage | Supabase Storage | **Keep Free Tier** (1 GB private bucket, 3-step signed URLs) | ✅ Free Tier |
| AI provider | "Provider-independent layer" | **No paid APIs / no OpenAI.** Optional **Gemini Free Tier** / **Groq Free** / **local Ollama** | 🔁 Free Only |
| Agent framework | Not specified | **Plain Python orchestrator + PydanticAI** (12 logical modules in one backend, MIT) | ✅ Approved |
| Document processing | "Python services" | **`pypdfium2` + `pdfplumber` + `python-docx`** (all permissive open-source, $0) | ✅ Approved |
| OCR | Unspecified | **Best-effort free OCR:** optional Gemini Free Vision or `pytesseract` (no paid Cloud Vision) | 🔁 Free Only |
| Background jobs | Redis + Celery | **FastAPI `BackgroundTasks` (in-process) + `processing_jobs` retry handling** (no Redis/Celery/2nd worker) | 🔁 Simplified |
| Voice | Unspecified | **Postponed** (or optional browser-only Web Speech API prototype) | ⏳ Postponed |
| Frontend hosting | Vercel | **Vercel Hobby ($0)** — strictly non-commercial personal prototype | ✅ Free Tier |
| Backend hosting | "Container-based" | **Railway Free ($0 / $1 monthly credit)** — single `api` service with sleep-on-idle | ✅ Free Tier |
| Monitoring | Unspecified | Built-in Railway/Vercel logs + structured Python logging (no paid Sentry) | 🔁 Simplified |

---

## 1. Frontend Framework

**SAD:** Next.js + React + TypeScript + Tailwind CSS.

**Evaluation**

| Option | Pros | Cons |
|---|---|---|
| **Next.js (App Router)** | Most popular React framework; excellent AI-assistant knowledge; first-class Vercel hosting; SEO for landing pages; file-based routing | More concepts (server vs client components) than a plain SPA |
| Vite + React (SPA) | Simpler mental model; fast | No SEO for landing/marketing pages; you'd host the landing page separately |
| Remix / SvelteKit | Good DX | Less AI-assistant training data; smaller ecosystem in Pakistan job market |

**Recommendation: Keep Next.js**, with one rule: **Next.js is only the user interface.** No business logic or database queries in Next.js server code — all data comes from FastAPI. This keeps the "separate frontend/backend" requirement clean.

**Supporting libraries (all free / open source):**

| Purpose | Library | Why |
|---|---|---|
| UI components | **shadcn/ui** (built on Radix) | Accessible, copy-in components; easy to theme with your brand colours |
| Styling | Tailwind CSS | As proposed |
| Server data fetching/caching | **TanStack Query** | Handles loading/error states, polling job status, caching |
| Forms + validation | react-hook-form + **zod** | Client-side validation (PRD requirement) |
| API types | **openapi-typescript** (+ `openapi-fetch`) | Generates TypeScript types from FastAPI's OpenAPI → the two apps stay in sync |
| Auth client | `@supabase/supabase-js` / `@supabase/ssr` | Login, signup, session refresh |
| Charts | Recharts | Score progression, mastery charts |
| Math rendering | KaTeX (via `react-markdown` + `rehype-katex`) | Equations in explanations and questions |
| Markdown rendering | react-markdown | AI answers are returned as Markdown |
| i18n / RTL (Phase 2) | next-intl | Urdu UI later; `dir="auto"` for mixed text now |
| PDF preview | react-pdf (pdf.js) | "Explain This Page", page previews |
| Testing | Vitest + Testing Library; Playwright for end-to-end | |

---

## 2. Backend Framework

**SAD:** Python + FastAPI.

**Evaluation:** Python is the strongest ecosystem for AI, document processing, and OCR. FastAPI gives automatic OpenAPI documentation, async support (good for slow AI calls), and Pydantic validation. Alternatives (Node/NestJS, Django) would either weaken the AI/document tooling or add weight.

**Recommendation: Keep FastAPI.** Organise it as a **modular monolith** — one codebase, clearly separated modules — deployed as two processes: `api` (web requests) and `worker` (background jobs).

| Concern | Choice | Beginner explanation |
|---|---|---|
| Package/env manager | **uv** | One fast tool to install Python packages and manage the virtual environment |
| Validation / schemas | Pydantic v2 | Describes the shape of request/response data and validates it |
| Database access | **SQLAlchemy 2.0 (async) + asyncpg** | Python code that talks to Postgres safely |
| Migrations | **Alembic** | Versioned "change scripts" for the database structure; single source of truth |
| Settings / secrets | pydantic-settings + `.env` | Reads secrets from environment variables (never hard-coded) |
| Rate limiting | slowapi (or platform-level) | Protects AI endpoints from abuse |
| Lint/format | Ruff | Keeps code style consistent automatically |
| Tests | pytest + httpx | Automated tests for APIs |
| Errors | Sentry SDK | Sends crashes to a dashboard |

---

## 3. Database

**SAD:** PostgreSQL via Supabase. **Approved: Supabase Free Tier ($0).**

- Postgres handles relational data, JSON, full-text search **and** vectors (`pgvector`) in one place — fewer services.
- **Free Tier Limits:** **500 MB** database size, **1 GB** file storage, **5 GB** egress, pauses after **7 days** of inactivity (can be unpaused manually in the dashboard), and **no automated daily backups** (perform periodic manual exports).
- One Supabase Free project for the personal learning prototype.

---

## 4. Authentication

**SAD:** Supabase Auth. **Recommendation: Keep.**

How it works (simple version):
1. The **frontend** uses Supabase's library to sign up / log in. Supabase returns a **JWT** (a signed digital pass).
2. The frontend sends this pass in every API call: `Authorization: Bearer <token>`.
3. **FastAPI verifies** the pass using Supabase's public signing keys (JWKS) and reads the user id from it.
4. FastAPI then checks that the user owns the workspace being accessed.

Recommended login methods for Pakistan MVP: **Email + password**, **Email magic link**, **Google sign-in**. Phone/SMS OTP is popular in Pakistan but SMS costs money per message — defer until monetization is clear.

**Alternatives:** Clerk (great UX, costs more at scale, extra vendor), Firebase Auth (fine, but splits you across Google + Supabase), building your own (not recommended — security risk).

---

## 5. File Storage

**SAD:** Supabase Storage. **Recommendation: Keep**, with these rules:

- **Private bucket** `materials` (never public).
- Path pattern: `{user_id}/{workspace_id}/{material_id}/original.{ext}` (+ `pages/{n}.png` for rendered pages).
- **Direct upload with signed URLs:** the backend creates a one-time upload link; the browser uploads the file straight to storage; then tells the backend "upload complete". This avoids pushing 50 MB files through the API server (faster, cheaper, fewer timeouts).
- Downloads also use **short-lived signed URLs** (e.g. 5 minutes).
- Backend validates file type by content (magic bytes), not just by file extension.

**Alternative:** Cloudflare R2 (cheaper egress at scale) — reconsider only if storage bills grow.

---

## 6. AI Model Providers ($0 Only — No Paid APIs)

**SAD:** "Provider-independent AI service layer."

**Approved Strategy:**
- **Strictly $0 — no OpenAI and no paid AI fallback.**
- **Gemini Free Tier is optional, not compulsory.** Because Gemini Free Tier has strict rate limits (10–15 RPM Flash, 2–5 RPM Pro, 50–1,500 RPD) and allows Google to use submitted data for product improvement, it is used **only** for non-sensitive sample study materials in this personal prototype.
- **Free / Open-Source Alternatives behind the same thin LLM Gateway:**
  - **Local development:** **Ollama** (100% free, open-source, runs locally on your PC).
  - **Cloud free alternative:** **Groq Free Tier** (no credit card required; 30 RPM, 1,000 RPD, 8k TPM) for short text/JSON tasks.
- If a feature (such as batch OCR of large scanned books or multi-pass evaluation) exceeds free limits, **simplify or postpone it** rather than adding paid APIs.
- Model names live in `.env` config, never hard-coded.

---

## 7. RAG and Vector Database

> **Beginner note:** *RAG* = Retrieval-Augmented Generation. Before the AI answers, we **search the learner's own book** for the most relevant passages and give only those to the AI, so answers are based on the book and can cite page numbers.

**SAD:** `pgvector`. **Approved: Keep `pgvector` inside Supabase Free Postgres.**

- No separate vector database needed.
- Every search is **filtered by `workspace_id`** first → isolation + speed.
- **Hybrid search:** combine vector similarity with Postgres keyword search (`tsvector`, `simple` config).
- **Embeddings ($0):** `gemini-embedding-001` (Free Tier) configured at **`768` dimensions** (`output_dimensionality=768`) to keep storage small inside Supabase Free's 500 MB DB limit — or an open-source local embedding model via **Ollama** during local-only runs. Store `embedding_model` on every chunk.
- **Chunking:** ~500–800 tokens per chunk with ~10–15% overlap, preserving chapter and page numbers.

---

## 8. OCR and Document Processing ($0 Only)

| Input | Approved Free Tool | Notes |
|---|---|---|
| Digital PDFs (text layer) | **`pypdfium2`** (Apache-2.0/BSD) + **`pdfplumber`** (MIT) | Permissive licences, fast, $0, low RAM. (No AGPL PyMuPDF.) |
| Word (`.docx`) | **`python-docx`** (MIT) | Ask user to resave legacy `.doc` as `.docx` or PDF. |
| Scanned PDFs / images / handwriting | **Optional Gemini Flash Free Vision** (small batches) or **Tesseract (`pytesseract`)** | **No paid Google Cloud Vision.** Scanned Urdu Nastaliq & handwriting are **best-effort** with learner-editable `corrected_text`. |
| URLs | **Postponed to Phase 2** | Avoids SSRF risks in prototype. |

---

## 9. Background Job Processing (Simplified In-Process)

**SAD:** Redis + Celery. *(Earlier draft proposed Procrastinate + a 2nd Railway worker.)*

**Approved $0 Simplification:**
- **No Redis, no Celery, no Procrastinate, and no separate `worker` service.**
- Running a 2nd always-on worker container on Railway would exhaust the $1/month free credit.
- Instead, the **single FastAPI service** runs document ingestion and test generation using **FastAPI `BackgroundTasks`** (in-process async tasks) backed by the **`processing_jobs` table** in PostgreSQL.
- **Retry & Recovery:** Each step (extract, OCR, chunk, embed) updates `processing_jobs` and upserts per page. If a task fails (e.g. `429` rate limit or Railway idle sleep), the job is marked `failed` with its last completed step and the user can click **Retry**.
- **Tightened limits for in-process reliability:** **10 MB / 100 pages per file, 5 files per workspace.**

---

## 10. Voice Services (Product Phase 2)

| Need | Recommended | Alternatives | Notes |
|---|---|---|---|
| Speech-to-text (STT) | Gemini audio input or Google Cloud Speech-to-Text (`ur-PK`, `en-PK`) | OpenAI transcription models | Test Urdu + code-switched Urdu/English speech |
| Text-to-speech (TTS) | **Azure AI Speech** (has Pakistani Urdu neural voices) or Google Cloud TTS | ElevenLabs (high quality, pricier) | **Roman Urdu cannot be read correctly by TTS** — convert Roman Urdu → Urdu script before speaking |
| Real-time conversation (Phase 3) | Gemini Live API / OpenAI Realtime | — | Expensive; only after demand is proven |
| Browser-only fallback | Web Speech API | — | Free but inconsistent across browsers; use for prototypes only |

Start with **push-to-talk** (record → transcribe → answer → speak), not live duplex voice.

---

## 11. Hosting and Deployment ($0 Only)

| Component | Approved Free Choice | Why |
|---|---|---|
| Frontend | **Vercel Hobby ($0)** | Built for Next.js; preview URLs; strictly **non-commercial personal prototype** |
| Backend | **Railway Free ($0 / $1 recurring credit)** | Single FastAPI `api` service with **Sleep-on-Idle** enabled |
| Database / Auth / Storage | **Supabase Free ($0)** | 500 MB DB, 1 GB storage, 50k MAU Auth; pauses after 7d inactivity |
| Monitoring / CI | **GitHub Actions (free) + built-in platform logs** | No paid Sentry or external monitoring |

**Repository layout:** One GitHub **monorepo** containing two independent apps (`frontend/` and `backend/`), plus `docs/` and `.agents/`.

---

## 12. Monthly Cost Summary

| Item | Monthly Cost |
|---|---|
| Vercel Hobby | **$0** |
| Railway Free (single sleeping `api` service within $1 credit) | **$0** |
| Supabase Free | **$0** |
| AI (Gemini Free Tier optional / Groq Free / local Ollama) | **$0** |
| GitHub | **$0** |
| **Total** | **$0 / month** |

---

## 13. What We Are Deliberately NOT Using (and Why)

| Tool | Reason |
|---|---|
| Paid plans (Vercel Pro, Railway Pro, Supabase Pro) | Strictly $0 budget; personal non-commercial prototype only |
| OpenAI / paid AI APIs / Google Cloud Vision | Strictly $0 budget |
| Redis + Celery / Procrastinate + 2nd Worker | Too many moving parts and exceeds Railway Free $1/mo credit |
| Microservices / Kubernetes / Separate Vector DB | Overkill; single FastAPI modular monolith + `pgvector` is sufficient |
| LangChain / LlamaIndex | Heavy abstractions; plain Python + PydanticAI is simpler |
| PyMuPDF | AGPL licence restriction |
| Heavy local PyTorch/OCR models in cloud container | Exceeds Railway Free container RAM limits |
