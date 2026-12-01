# SelfriseMind — Database Schema Design

**Database:** PostgreSQL (Supabase) with the `pgvector` extension
**Status:** Proposed design for approval. Migrations will be written with **Alembic** only after approval.

> **Beginner note — key terms**
> - **Table:** like a spreadsheet tab (e.g. `workspaces`).
> - **Primary key (PK):** the unique ID of each row. We use `uuid` (random, unguessable IDs) almost everywhere.
> - **Foreign key (FK):** a column that points to a row in another table (e.g. `materials.workspace_id → workspaces.id`). The database refuses invalid links.
> - **Index:** like a book index — makes searching fast.
> - **Normalized:** each fact is stored in one place only, to avoid contradictions.
> - **Soft delete:** instead of erasing a row, we set `deleted_at`; it disappears from the app but can be recovered or purged later.

---

## 1. Design Principles

1. **Every workspace-owned table has a `workspace_id` column**, even child tables (e.g. `document_chunks`, `questions`, `messages`). This lets every query and every vector search be filtered with a single condition — the foundation of workspace isolation.
2. **Composite foreign keys guarantee consistency** of that denormalized `workspace_id` (e.g. a question can't claim workspace A while its assessment belongs to workspace B). See §4.3.
3. **History is append-only.** Test attempts, answer evaluations, revision events and study-plan versions are never overwritten — new rows are added.
4. **Current state is kept in small "snapshot" tables** (`topic_mastery`, `analytics_daily_snapshots`) so dashboards are fast, while the full history remains in the event/attempt tables.
5. **Enums as `text` + `CHECK` constraints** (easier to change via migrations than Postgres `ENUM` types).
6. **Timestamps:** `timestamptz` (stored in UTC; displayed in `Asia/Karachi` by the frontend).
7. **IDs:** `uuid` generated with `gen_random_uuid()`; exceptions: high-volume logs use `bigint` identity.
8. **Answer keys are stored separately** from questions so they can never be accidentally sent to a learner during a test.
9. Standard columns on most tables: `created_at timestamptz NOT NULL DEFAULT now()`, `updated_at timestamptz` (maintained by the app or a trigger).

---

## 2. Domain Overview

| Domain | Tables |
|---|---|
| Identity & profile | `users`, `user_profiles`, `user_consents` |
| Subjects | `subjects` |
| Workspaces | `workspaces`, `workspace_settings` |
| Materials & document intelligence | `materials`, `processing_jobs`, `document_pages`, `topics`, `topic_sources`, `document_chunks` |
| AI Teacher | `conversations`, `messages`, `message_citations` |
| Assessments & tests | `test_patterns`, `assessments`, `assessment_topics`, `questions`, `question_options`, `question_sources`, `answer_keys`, `test_attempts`, `submitted_answers`, `answer_evaluations` |
| Mastery | `topic_mastery` |
| Revision | `revision_items`, `revision_events` |
| Study planning | `study_plans`, `study_tasks` |
| Activity & analytics | `learning_sessions`, `learning_events`, `analytics_daily_snapshots` |
| Voice (Phase 2) | `voice_interactions` |
| Gamification (Phase 2) | `achievements`, `user_achievements`, `point_transactions`, `user_streaks` |
| Operations | `ai_runs`, `usage_counters`, `audit_logs` |

**MVP tables:** everything except Voice and Gamification (those are created in Phase 2 migrations, but designed now so nothing has to be restructured).

---

## 3. Table Definitions

Notation: **PK** primary key · **FK** foreign key · **UQ** unique · **NN** not null · `?` nullable.

### 3.1 Identity & Profile

#### `users` — app-level mirror of Supabase `auth.users`
| Column | Type | Constraints / Notes |
|---|---|---|
| id | uuid | **PK**; equals `auth.users.id` (FK to `auth.users(id)` ON DELETE CASCADE) |
| email | text | NN, UQ (lower-case) |
| role | text | NN, default `'learner'`; CHECK in (`learner`,`admin`) — `parent`,`teacher` reserved for future |
| account_status | text | NN, default `'active'`; CHECK in (`active`,`suspended`,`pending_deletion`,`deleted`) |
| last_login_at | timestamptz? | |
| created_at / updated_at | timestamptz | |
| deleted_at | timestamptz? | soft delete; purge job removes data after 30 days (proposal G-15) |

#### `user_profiles` — one-to-one with users
| Column | Type | Notes |
|---|---|---|
| user_id | uuid | **PK**, FK → users.id ON DELETE CASCADE |
| display_name | text | NN |
| age_group | text? | CHECK in (`under_13`,`13_17`,`18_24`,`25_plus`) — we store a range, not birth date (data minimization) |
| education_level | text? | e.g. `primary`, `matric`, `intermediate`, `o_level`, `a_level`, `undergraduate`, `professional`, `other` |
| preferred_language | text | NN default `'en'`; explanation language: `en`,`ur`,`roman_ur`,`ar`, … |
| ui_language | text | NN default `'en'` |
| timezone | text | NN default `'Asia/Karachi'` |
| learning_preferences | jsonb | NN default `'{}'` — e.g. `{ "explanation_style": "examples_first" }` |
| onboarding_completed_at | timestamptz? | |
| created_at / updated_at | timestamptz | |

#### `user_consents` — legal acceptances (append-only)
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → users.id |
| consent_type | text | CHECK in (`terms`,`privacy`,`guardian_consent`,`marketing`) |
| document_version | text | NN (e.g. `terms-2026-12`) |
| granted | boolean | NN |
| granted_at | timestamptz | NN default now() |

Index: `(user_id, consent_type, granted_at DESC)`.

---

### 3.2 Subjects

#### `subjects` — global catalogue (featured + AI-discovered)
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| name | text | NN (display, e.g. "Arabic – Sarf & Nahw" belongs to *workspace*, subject = "Arabic") |
| slug | text | NN, UQ (`arabic`) |
| is_featured | boolean | NN default false (Mathematics, English, Urdu… from PRD §3) |
| origin | text | CHECK in (`seeded`,`ai_detected`) |
| created_at | timestamptz | |

Subjects contain **no learning content** — only names. They are shared across users (safe: no private data).

---

### 3.3 Workspaces

#### `workspaces`
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| owner_id | uuid | NN, FK → users.id ON DELETE CASCADE |
| name | text | NN (e.g. "English – Grammar Book") |
| description | text? | |
| primary_subject_id | uuid? | FK → subjects.id ON DELETE SET NULL |
| subject_status | text | NN default `'pending'`; CHECK in (`pending`,`ai_suggested`,`needs_confirmation`,`confirmed`) |
| subject_confidence | numeric(4,3)? | 0–1, from the classifier |
| learning_goal | text? | free text goal |
| target_date | date? | e.g. exam date |
| status | text | NN default `'active'`; CHECK in (`active`,`archived`) |
| last_activity_at | timestamptz? | for "Continue Learning" |
| created_at / updated_at | timestamptz | |
| deleted_at | timestamptz? | soft delete |

Constraints: **UQ `(id, owner_id)`** (needed by composite FKs, §4.3).
Indexes: `(owner_id, status) WHERE deleted_at IS NULL`, `(owner_id, last_activity_at DESC)`.

#### `workspace_settings` — one-to-one
| Column | Type | Notes |
|---|---|---|
| workspace_id | uuid | **PK**, FK → workspaces.id ON DELETE CASCADE |
| answer_mode | text | NN default `'mixed_labeled'`; CHECK in (`source_only`,`mixed_labeled`) (proposal G-11) |
| explanation_language | text? | overrides profile language for this workspace |
| learner_level | text? | `beginner`,`intermediate`,`advanced` (from diagnostic or user) |
| daily_study_minutes | smallint? | CHECK 5–600 |
| study_days | smallint[] | default `{1,2,3,4,5,6}` (ISO weekdays) |
| settings | jsonb | NN default `'{}'` for future flags |
| updated_at | timestamptz | |

---

### 3.4 Materials & Document Intelligence

#### `materials` — one uploaded file or URL
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| workspace_id | uuid | NN, FK → workspaces.id ON DELETE CASCADE |
| uploaded_by | uuid | NN, FK → users.id |
| title | text | NN |
| material_category | text | NN; CHECK in (`learning`,`test_reference`) — PRD §5.2 A/B |
| material_type | text | NN; CHECK in (`book`,`syllabus`,`class_notes`,`chapter`,`study_guide`,`document`,`past_paper`,`sample_paper`,`exam_pattern`,`marking_scheme`,`other`) |
| source_type | text | NN; CHECK in (`file`,`url`) |
| original_filename | text? | |
| mime_type | text? | validated server-side |
| file_size_bytes | bigint? | CHECK ≤ configured limit |
| page_count | integer? | |
| storage_path | text? | private bucket path; NULL for URLs |
| source_url | text? | for URL materials |
| checksum_sha256 | text? | detect duplicate uploads within a workspace |
| detected_language | text? | dominant language |
| processing_status | text | NN default `'awaiting_upload'`; CHECK in (`awaiting_upload`,`queued`,`processing`,`needs_review`,`ready`,`failed`) |
| processing_error | text? | user-friendly message |
| copyright_attested_at | timestamptz? | optional — populated only if learner explicitly attested |
| created_at / updated_at | timestamptz | |
| deleted_at | timestamptz? | delete cascades to pages/chunks via purge job |

Constraints: UQ `(id, workspace_id)`; partial UQ `(workspace_id, checksum_sha256) WHERE deleted_at IS NULL`.
Indexes: `(workspace_id, material_category) WHERE deleted_at IS NULL`, `(processing_status)`.

#### `processing_jobs` — user-visible background job tracking (all long tasks)
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | NN, FK → users.id |
| workspace_id | uuid? | FK → workspaces.id ON DELETE CASCADE |
| job_type | text | NN; CHECK in (`document_ingestion`,`material_reindex`,`assessment_generation`,`attempt_evaluation`,`study_plan_generation`,`test_pattern_analysis`,`analytics_rollup`,`account_purge`) |
| subject_type / subject_id | text / uuid? | what the job is about (e.g. `material`, `<material_id>`) |
| status | text | NN; CHECK in (`queued`,`running`,`succeeded`,`failed`,`cancelled`) |
| current_step | text? | e.g. `ocr`, `chunking`, `embedding` |
| progress_pct | smallint | NN default 0; CHECK 0–100 |
| attempt_count | smallint | NN default 0 |
| max_attempts | smallint | NN default 3 |
| error_code / error_message | text? | |
| idempotency_key | text? | partial UQ `(user_id, idempotency_key)` |
| payload / result | jsonb? | |
| queued_at / started_at / finished_at | timestamptz | |

Indexes: `(subject_type, subject_id)`, `(user_id, queued_at DESC)`, `(status) WHERE status IN ('queued','running')`.
*(Procrastinate keeps its own internal queue tables; this table is our product-level view of progress.)*

#### `document_pages` — extracted text per page
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| material_id | uuid | NN |
| workspace_id | uuid | NN |
| page_number | integer | NN, CHECK ≥ 1 |
| extraction_method | text | CHECK in (`text_layer`,`vision_ocr`,`cloud_ocr`,`docx`,`html`) |
| extracted_text | text | NN (raw) |
| corrected_text | text? | learner edit (G-22); when present it is used instead of raw |
| extraction_confidence | numeric(4,3)? | 0–1 |
| language | text? | |
| needs_review | boolean | NN default false (low confidence) |
| page_image_path | text? | rendered PNG in storage (for previews and "Explain This Page") |
| created_at / updated_at | timestamptz | |

Constraints: FK `(material_id, workspace_id)` → `materials(id, workspace_id)` ON DELETE CASCADE; **UQ `(material_id, page_number)`**.

#### `topics` — learning hierarchy (chapter → topic → subtopic → concept)
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| workspace_id | uuid | NN, FK → workspaces.id ON DELETE CASCADE |
| parent_topic_id | uuid? | self-FK `(parent_topic_id, workspace_id)` → `topics(id, workspace_id)` — parent must be in same workspace |
| title | text | NN |
| topic_type | text | NN; CHECK in (`unit`,`chapter`,`topic`,`subtopic`,`concept`) |
| description | text? | AI summary |
| order_index | integer | NN default 0 (sort among siblings) |
| depth | smallint | NN default 0 |
| origin | text | NN; CHECK in (`ai_detected`,`syllabus`,`user_created`) |
| subject_label | text? | for mixed-subject books |
| is_confirmed | boolean | NN default false |
| created_at / updated_at / deleted_at | timestamptz | |

Constraints: UQ `(id, workspace_id)`. Indexes: `(workspace_id, parent_topic_id, order_index)`.

#### `topic_sources` — where a topic appears in materials (many-to-many)
| Column | Type | Notes |
|---|---|---|
| topic_id | uuid | PK part; FK `(topic_id, workspace_id)` → topics |
| material_id | uuid | PK part; FK `(material_id, workspace_id)` → materials |
| workspace_id | uuid | NN |
| start_page / end_page | integer? | |
| mapping_confidence | numeric(4,3)? | |

Lets one topic link to the book, the notes and the syllabus at the same time (solves G-05 without duplicating topics).

#### `document_chunks` — searchable pieces of text with embeddings
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| workspace_id | uuid | NN |
| material_id | uuid | NN; FK `(material_id, workspace_id)` → materials ON DELETE CASCADE |
| topic_id | uuid? | FK `(topic_id, workspace_id)` → topics ON DELETE SET NULL |
| chunk_index | integer | NN (order within material) |
| page_start / page_end | integer | NN |
| heading_path | text? | e.g. "Ch 3 › Newton's Laws › Second Law" (shown in citations) |
| content | text | NN |
| content_tsv | tsvector | GENERATED from content (`simple` config) for keyword search |
| token_count | integer | NN |
| language | text? | |
| embedding | vector(768) | NN — dimension fixed by approved embedding model |
| embedding_model | text | NN (e.g. `gemini-embedding@768`) |
| created_at | timestamptz | |

Indexes:
- **HNSW** on `embedding vector_cosine_ops` (approximate nearest neighbour search).
- B-tree `(workspace_id, material_id)`; `(workspace_id, topic_id)`.
- GIN on `content_tsv`; optional GIN trigram on `content` (`pg_trgm`) for Roman Urdu fuzzy matching.

> **Isolation note:** the retrieval function *always* applies `WHERE workspace_id = :ctx_workspace_id AND material is not deleted`. The AI model never supplies this value (see `AI_AGENT_WORKFLOWS.md` §7).

---

### 3.5 AI Teacher

#### `conversations`
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| workspace_id | uuid | NN, FK → workspaces.id ON DELETE CASCADE |
| user_id | uuid | NN, FK → users.id |
| title | text? | auto-generated from first question |
| mode | text | NN default `'teacher'`; CHECK in (`teacher`,`revision`,`voice`) |
| topic_id | uuid? | FK `(topic_id, workspace_id)` → topics (focus topic) |
| revision_item_id | uuid? | when opened from Revision Center ("Ask the AI Teacher") |
| created_at / updated_at / archived_at | timestamptz | |

Constraints: UQ `(id, workspace_id)`. Index `(workspace_id, user_id, updated_at DESC)`.

#### `messages`
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| conversation_id | uuid | NN; FK `(conversation_id, workspace_id)` → conversations ON DELETE CASCADE |
| workspace_id | uuid | NN |
| role | text | NN; CHECK in (`user`,`assistant`,`system_note`) |
| content | text | NN (Markdown) |
| learning_action | text? | CHECK in (`ask_book`,`explain_page`,`teach_again`,`explain_examples`,`simplify`,`test_understanding`,`free_chat`) — PRD §5.1 |
| input_mode | text | NN default `'text'`; CHECK in (`text`,`voice`) |
| language | text? | |
| grounding_status | text? | assistant only; CHECK in (`grounded`,`partially_grounded`,`general_knowledge`,`insufficient_source`) |
| page_context | jsonb? | e.g. `{ "material_id": "...", "page": 42 }` for "Explain This Page" |
| ai_run_id | uuid? | FK → ai_runs.id |
| feedback_rating | smallint? | −1 / +1 (G-12) |
| feedback_comment | text? | |
| created_at | timestamptz | |

Index: `(conversation_id, created_at)`.

#### `message_citations` — normalized source references
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| message_id | uuid | NN, FK → messages.id ON DELETE CASCADE |
| workspace_id | uuid | NN |
| chunk_id | uuid? | FK → document_chunks.id ON DELETE SET NULL (chunk may be re-indexed) |
| material_id | uuid | NN (kept even if chunk removed) |
| page_number | integer? | |
| quote_snippet | text? | short excerpt shown in UI |
| relevance_score | numeric(5,4)? | |

Index: `(message_id)`.

---

### 3.6 Assessments & Tests

> **Design decision (needs approval):** diagnostics, practice tests, chapter tests, full-syllabus tests, surprise tests, exam simulations, revision practice and "Test My Understanding" quizzes are all rows in **one `assessments` table** with an `assessment_type`. One generation pipeline, one attempt/evaluation pipeline, one history.

#### `test_patterns` — exam structures from past papers or the internet
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| workspace_id | uuid | NN, FK → workspaces.id ON DELETE CASCADE |
| name | text | NN (e.g. "BISE Lahore Matric Physics pattern") |
| origin | text | NN; CHECK in (`uploaded_paper`,`internet`,`user_defined`) |
| source_material_id | uuid? | FK `(source_material_id, workspace_id)` → materials |
| source_url | text? | required when origin = internet (PRD §5.5) |
| source_retrieved_at | timestamptz? | required when origin = internet |
| pattern_spec | jsonb | NN — sections, question types, counts, marks, choice rules, duration (validated by a Pydantic schema) |
| confidence | numeric(4,3)? | |
| created_at | timestamptz | |

CHECK: `origin <> 'internet' OR (source_url IS NOT NULL AND source_retrieved_at IS NOT NULL)`.

#### `assessments`
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| workspace_id | uuid | NN, FK → workspaces.id ON DELETE CASCADE |
| created_by | uuid | NN, FK → users.id |
| assessment_type | text | NN; CHECK in (`diagnostic`,`practice`,`chapter`,`full_syllabus`,`quarterly`,`surprise`,`exam_simulation`,`revision`,`understanding_check`) |
| scope_type | text? | additive: `concept`,`topic`,`chapter`,`multi_chapter`,`complete_book`,`quarter` |
| quarter_id | uuid? | additive FK → `study_quarters.id` ON DELETE SET NULL |
| title | text | NN |
| status | text | NN; CHECK in (`generating`,`ready`,`failed`,`archived`) |
| difficulty | text | NN; CHECK in (`easy`,`medium`,`hard`,`mixed`,`adaptive`) |
| total_marks | numeric(6,2) | NN |
| duration_minutes | smallint? | NULL = untimed |
| test_pattern_id | uuid? | FK `(test_pattern_id, workspace_id)` → test_patterns |
| revision_item_id | uuid? | when type = revision (single-item practice) |
| hide_questions_until_start | boolean | NN default false (true for surprise tests) |
| config | jsonb | NN — snapshot of the request (types, counts, topics) for reproducibility |
| generation_job_id | uuid? | FK → processing_jobs.id |
| created_at | timestamptz | |

Constraints: UQ `(id, workspace_id)`. Index `(workspace_id, assessment_type, created_at DESC)`.

#### `assessment_topics` — topics covered (many-to-many)
| assessment_id (PK part) | topic_id (PK part) | workspace_id NN | weight numeric(4,3)? |
Composite FKs to `assessments(id, workspace_id)` and `topics(id, workspace_id)`.

#### `questions`
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| assessment_id | uuid | NN; FK `(assessment_id, workspace_id)` → assessments ON DELETE CASCADE |
| workspace_id | uuid | NN |
| topic_id | uuid? | FK `(topic_id, workspace_id)` → topics ON DELETE SET NULL |
| question_type | text | NN; legacy-compatible CHECK in (`mcq`,`short`,`long`,`true_false`,`fill_blank`,`practical`,`extended`) — preserved for backward compatibility |
| activity_type | text? | additive extensible registry key (e.g. `mcq`,`matching`,`numerical`,`give_reasons`,`flashcard`,`bilingual_recall`,`translation`,`grammar`,`definitions_differences`,`sequence_ordering`,`case_application`,`diagram_labeling`); backfilled from `question_type` and validated in application code so new formats need no DDL migration |
| payload | jsonb? | additive format-specific structured data (matching pairs, ordered items, blanks, flashcard front/back, formula variables) |
| evaluation_strategy | text? | additive (`deterministic`,`normalized_text`,`pair_check`,`order_check`,`ai_rubric`,`self_rated`) |
| scoring_rules | jsonb? | additive partial-credit / unit / rubric rules |
| question_text | text | NN (Markdown + LaTeX) |
| difficulty | text | NN; CHECK in (`easy`,`medium`,`hard`) |
| marks | numeric(5,2) | NN, CHECK > 0 |
| order_index | integer | NN |
| section_label | text? | e.g. "Section B – Short Questions" |
| language | text? | |
| grounding_status | text | NN; CHECK in (`grounded`,`general_knowledge`) — questions should be grounded by default |
| created_at | timestamptz | |

Index `(assessment_id, order_index)`, `(workspace_id, topic_id)`.

#### `question_options` — MCQ / True-False choices
| id PK | question_id NN FK ON DELETE CASCADE | label text (A, B, C…) | option_text text NN | order_index int NN |
UQ `(question_id, label)`. **No `is_correct` here** — correctness lives in `answer_keys`.

#### `answer_keys` — hidden from learners until evaluation
| Column | Type | Notes |
|---|---|---|
| question_id | uuid | **PK**, FK → questions.id ON DELETE CASCADE |
| correct_option_id | uuid? | FK → question_options.id (MCQ/TF) |
| correct_text | text? | model answer |
| acceptable_answers | text[]? | for fill-in-the-blank (normalized variants) |
| expected_points | jsonb? | list of key points with marks for short/long answers |
| rubric | jsonb? | partial-credit rules; may be derived from an uploaded marking scheme |
| explanation | text? | shown after submission |
| source_verified | boolean | NN default false — set true when generator's cited source supports the answer |

#### `question_sources` — source passages a question was built from
| question_id (PK part) | chunk_id (PK part, FK ON DELETE SET NULL → nullable surrogate PK alternative) | material_id NN | page_number int? |
(Implementation: surrogate `id uuid PK` + UQ `(question_id, chunk_id)` to allow nullable chunk_id.)

#### `test_attempts` — every attempt is kept forever
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| assessment_id | uuid | NN; FK `(assessment_id, workspace_id)` → assessments |
| workspace_id | uuid | NN |
| user_id | uuid | NN, FK → users.id |
| attempt_number | integer | NN (1, 2, 3… per user per assessment) |
| status | text | NN; CHECK in (`in_progress`,`submitted`,`evaluating`,`evaluated`,`evaluation_failed`,`expired`,`abandoned`) |
| started_at | timestamptz | NN |
| deadline_at | timestamptz? | server-enforced timer (G-24) |
| submitted_at / evaluated_at | timestamptz? | |
| score | numeric(6,2)? | |
| total_marks | numeric(6,2) | NN (copied at start) |
| percentage | numeric(5,2)? | |
| needs_review | boolean | NN default false (any low-confidence evaluation) |
| option_order | jsonb? | additive per-attempt shuffled option order map `{ question_id: [option_id...] }` |
| created_at | timestamptz | |

Constraints: **UQ `(assessment_id, user_id, attempt_number)`**; UQ `(id, workspace_id)`.
Indexes: `(workspace_id, user_id, submitted_at DESC)` (history, "latest result"), `(user_id, status) WHERE status = 'in_progress'`.

#### `submitted_answers`
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| attempt_id | uuid | NN; FK `(attempt_id, workspace_id)` → test_attempts ON DELETE CASCADE |
| workspace_id | uuid | NN |
| question_id | uuid | NN, FK → questions.id |
| answer_text | text? | |
| answer_payload | jsonb? | additive structured response (matched pairs, ordered sequence, multi-blank values, flashcard self-rating) |
| selected_option_id | uuid? | FK → question_options.id |
| answered_at | timestamptz | NN (autosave updates until submission, then locked) |

**UQ `(attempt_id, question_id)`**.

#### `answer_evaluations` — marking results (re-evaluations add new versions)
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| submitted_answer_id | uuid | NN, FK → submitted_answers.id ON DELETE CASCADE |
| workspace_id | uuid | NN |
| version | smallint | NN default 1; **UQ `(submitted_answer_id, version)`** |
| is_current | boolean | NN default true (partial UQ `(submitted_answer_id) WHERE is_current`) |
| result | text | NN; CHECK in (`correct`,`partially_correct`,`incorrect`,`unanswered`,`needs_review`) |
| awarded_marks | numeric(5,2) | NN |
| max_marks | numeric(5,2) | NN |
| feedback | text? | why correct/incorrect |
| suggested_answer | text? | |
| weak_concept | text? | the underlying concept missed |
| topic_id | uuid? | copied from question for fast analytics |
| confidence | numeric(4,3)? | |
| evaluator | text | NN; CHECK in (`deterministic`,`ai`,`learner_dispute_ai`,`human`) |
| ai_run_id | uuid? | FK → ai_runs.id |
| flagged_by_learner | boolean | NN default false |
| flag_reason | text? | dispute text (C-04) |
| created_at | timestamptz | |

Index `(workspace_id, topic_id, created_at DESC)`.

---

### 3.7 Mastery

#### `topic_mastery` — current performance per topic (fast snapshot)
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | NN |
| workspace_id | uuid | NN |
| topic_id | uuid | NN; FK `(topic_id, workspace_id)` → topics ON DELETE CASCADE |
| mastery_score | numeric(5,2) | NN default 0; CHECK 0–100 |
| mastery_level | text | NN; CHECK in (`not_started`,`weak`,`developing`,`proficient`,`mastered`) |
| evidence_count | integer | NN default 0 (number of evaluated answers considered) |
| last_attempt_id | uuid? | FK → test_attempts.id |
| last_assessed_at | timestamptz? | |
| learner_marked | text? | CHECK in (`done`,`confident`) — kept separate from evidence-based score |
| updated_at | timestamptz | |

**UQ `(user_id, topic_id)`**. Index `(workspace_id, mastery_level)`.
History of mastery is reconstructable from `answer_evaluations`; daily values are copied into `analytics_daily_snapshots` for charts. Flashcard self-ratings remain separate and must not automatically update `mastery_score` or `mastery_level`.

#### `study_quarters` & `study_quarter_topics` — configurable quarterly chapter grouping (P5)
- `study_quarters`: `id uuid PK`, `workspace_id uuid NN FK → workspaces.id ON DELETE CASCADE`, `title text NN`, `order_index int NN`, `created_at timestamptz`. UQ `(id, workspace_id)`.
- `study_quarter_topics`: `quarter_id uuid (PK part)`, `topic_id uuid (PK part)`, `workspace_id uuid NN`. Composite FKs to `study_quarters(id, workspace_id)` and `topics(id, workspace_id)`.

#### `vocabulary_items` — chapter/book vocabulary & bilingual terms (P5b)
- `id uuid PK`, `workspace_id uuid NN FK → workspaces.id ON DELETE CASCADE`, `material_id uuid? FK`, `topic_id uuid? FK`, `term text NN`, `meaning text NN`, `source_language text`, `target_language text`, `example_sentence text?`, `page_number int?`, `created_at timestamptz`.

> **Backward-Compatibility Strategy:** All Phase 5 schema additions (`activity_type`, `payload`, `evaluation_strategy`, `scoring_rules`, `answer_payload`, `option_order`, `scope_type`, `quarter_id`, `study_quarters`, `vocabulary_items`) are additive and nullable-safe. Existing `questions`, `test_attempts`, `submitted_answers`, `answer_evaluations`, and `revision_items` rows remain intact and readable without destructive constraint drops.

---

### 3.8 Revision

#### `revision_items`
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| workspace_id | uuid | NN, FK → workspaces.id ON DELETE CASCADE |
| user_id | uuid | NN |
| topic_id | uuid? | FK `(topic_id, workspace_id)` → topics |
| item_type | text | NN; CHECK in (`incorrect_answer`,`partial_answer`,`weak_topic`,`weak_vocabulary`,`concept_practice`) — PRD §5.7 |
| concept_key | text | NN — normalized concept label (or topic id) used for de-duplication |
| title | text | NN (shown in UI) |
| source_attempt_id | uuid? | FK → test_attempts.id |
| source_evaluation_id | uuid? | FK → answer_evaluations.id (the specific wrong answer) |
| status | text | NN default `'new'`; CHECK in (`new`,`needs_practice`,`in_progress`,`completed`) — PRD statuses |
| priority | smallint | NN default 50 (0–100) |
| times_reopened | integer | NN default 0 |
| occurrence_count | integer | NN default 1 (how many times this weakness was seen) |
| next_review_at | timestamptz? | simple spaced-repetition schedule |
| completed_at | timestamptz? | |
| completion_reason | text? | CHECK in (`mastered_by_test`,`learner_marked_done`,`learner_confident`) |
| created_at / updated_at | timestamptz | |

**De-duplication (PRD §11 "prevent duplicate revision records"):** partial UQ `(user_id, workspace_id, concept_key, item_type) WHERE status <> 'completed'`. If the same weakness appears again: an *active* item gets `occurrence_count + 1`; a *completed* item is **reopened** (`status = 'needs_practice'`, `times_reopened + 1`) — PRD §5.7 "return to the active queue". Completed items are never deleted (= revision history).

Indexes: `(workspace_id, user_id, status, priority DESC)`, `(user_id, next_review_at) WHERE status <> 'completed'`.

#### `revision_events` — full revision history (append-only)
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| revision_item_id | uuid | NN, FK → revision_items.id ON DELETE CASCADE |
| workspace_id | uuid | NN |
| event_type | text | NN; CHECK in (`created`,`status_changed`,`reopened`,`practice_started`,`practice_completed`,`explanation_viewed`,`teacher_asked`,`learner_marked`) |
| from_status / to_status | text? | |
| related_attempt_id | uuid? | FK → test_attempts.id (replaces SAD `revision_attempts`) |
| score_pct | numeric(5,2)? | |
| note | text? | |
| created_at | timestamptz | |

Index `(revision_item_id, created_at)`.

---

### 3.9 Study Planning

#### `study_plans` — versioned; regenerating creates a new version
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| workspace_id | uuid | NN, FK → workspaces.id ON DELETE CASCADE |
| user_id | uuid | NN |
| version | integer | NN; UQ `(workspace_id, version)` |
| status | text | NN; CHECK in (`draft`,`active`,`superseded`,`completed`) |
| start_date / end_date | date | NN / ? |
| daily_minutes | smallint | NN |
| generation_reason | text | NN; CHECK in (`initial`,`diagnostic_result`,`performance_update`,`user_request`,`user_edit`,`schedule_change`) |
| based_on_attempt_id | uuid? | FK → test_attempts.id |
| rationale | text? | AI explanation shown to learner ("why this plan") |
| inputs_snapshot | jsonb | NN — goals, time, weak topics used (auditability) |
| created_at / superseded_at | timestamptz | |

Partial **UQ `(workspace_id) WHERE status = 'active'`** — only one active plan per workspace.

#### `study_tasks`
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| study_plan_id | uuid | NN, FK → study_plans.id ON DELETE CASCADE |
| workspace_id | uuid | NN |
| topic_id | uuid? | FK `(topic_id, workspace_id)` → topics |
| task_type | text | NN; CHECK in (`learn`,`practice`,`revision`,`test`,`review`) |
| title | text | NN |
| scheduled_date | date | NN |
| estimated_minutes | smallint | NN |
| order_index | integer | NN |
| status | text | NN default `'pending'`; CHECK in (`pending`,`in_progress`,`completed`,`skipped`,`rescheduled`) |
| completed_at | timestamptz? | |
| revision_item_id | uuid? | FK → revision_items.id |
| assessment_id | uuid? | FK → assessments.id |
| user_modified | boolean | NN default false (learner edits are respected on regeneration) |
| created_at / updated_at | timestamptz | |

Indexes: `(workspace_id, scheduled_date)`, `(study_plan_id, scheduled_date, order_index)`.
"Planned vs completed" (PRD §5.3) = count by status per date.

---

### 3.10 Activity & Analytics

#### `learning_sessions` — study time (G-07)
| id PK | user_id NN | workspace_id NN | activity_type text CHECK in (`teacher`,`test`,`revision`,`reading`,`planning`,`voice`) | started_at NN | last_heartbeat_at NN | ended_at? | active_seconds int NN default 0 |
Index `(user_id, workspace_id, started_at DESC)`.

#### `learning_events` — append-only learning history log
| Column | Type | Notes |
|---|---|---|
| id | bigint identity | PK |
| user_id | uuid | NN |
| workspace_id | uuid? | |
| event_type | text | NN, e.g. `material.ready`, `attempt.evaluated`, `revision.completed`, `task.completed`, `topic.mastered` |
| entity_type / entity_id | text / uuid? | |
| metadata | jsonb | NN default `'{}'` |
| occurred_at | timestamptz | NN default now() |

Indexes: `(workspace_id, occurred_at DESC)`, `(user_id, occurred_at DESC)`. Can be partitioned by month later if it grows large.

#### `analytics_daily_snapshots` — precomputed per day for charts
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| user_id / workspace_id | uuid | NN |
| snapshot_date | date | NN; **UQ `(workspace_id, user_id, snapshot_date)`** |
| study_seconds | integer | |
| topics_completed / topics_pending / topics_total | integer | |
| avg_mastery | numeric(5,2) | |
| tests_taken | integer | |
| latest_score_pct | numeric(5,2)? | |
| revision_open / revision_completed | integer | |
| tasks_planned / tasks_completed | integer | |
| computed_at | timestamptz | |

Computed nightly (and after major events) by a background job. Overall (all-workspace) dashboard = aggregation query over these rows.

---

### 3.11 Voice — Phase 2

#### `voice_interactions`
| id PK | user_id NN | workspace_id NN | message_id? FK → messages | direction CHECK in (`speech_to_text`,`text_to_speech`) | audio_path text? | duration_ms int | language text | provider text | ai_run_id? | created_at | expires_at timestamptz NN (auto-delete audio, G-15) |

---

### 3.12 Gamification — Phase 2

| Table | Key columns |
|---|---|
| `achievements` | id PK, code UQ, name, description, points, criteria jsonb, is_active |
| `user_achievements` | id PK, user_id FK, achievement_id FK, workspace_id?, achieved_at; UQ `(user_id, achievement_id, workspace_id)` |
| `point_transactions` | id PK, user_id FK, workspace_id?, points int, reason text, source_type, source_id, created_at — points awarded for meaningful actions only (PRD §5.10), e.g. completing revision, not time spent |
| `user_streaks` | user_id PK, current_streak, longest_streak, last_active_date, streak_freeze_count |

---

### 3.13 Operations

#### `ai_runs` — every AI model call (cost, quality, debugging)
| Column | Type | Notes |
|---|---|---|
| id | uuid | PK |
| user_id | uuid? | |
| workspace_id | uuid? | |
| agent_name | text | NN (e.g. `teaching`, `question_generation`) |
| task_type | text | NN |
| provider / model | text | NN |
| prompt_version | text | NN (e.g. `teaching.v3`) |
| input_tokens / output_tokens | integer | |
| cost_usd | numeric(10,6) | |
| latency_ms | integer | |
| status | text | CHECK in (`success`,`error`,`fallback_used`,`validation_failed`) |
| error_code | text? | |
| job_id | uuid? | FK → processing_jobs.id |
| created_at | timestamptz | |

Indexes `(user_id, created_at DESC)`, `(agent_name, created_at DESC)`. **Prompts/responses are not stored here by default** (privacy); optional sampled debug logging in dev only.

#### `usage_counters` — quotas (G-01)
| user_id (PK part) | period_date date (PK part) | metric text (PK part, e.g. `teacher_messages`, `pages_processed`, `tests_generated`, `voice_seconds`) | count int NN |
Atomic increment with `INSERT … ON CONFLICT DO UPDATE`.

#### `audit_logs`
| id bigint identity PK | actor_user_id? | action text NN | entity_type | entity_id | ip_hash text? | user_agent text? | metadata jsonb | created_at |

---

## 4. Workspace-Level Data Isolation

### 4.1 Layers of protection

| Layer | Mechanism |
|---|---|
| 1. API routes | All workspace data lives under `/workspaces/{workspace_id}/...` |
| 2. FastAPI dependency | `get_workspace_context()` loads the workspace **with `owner_id = current_user.id`**; returns 404 if not found (404, not 403, so attackers can't discover IDs) |
| 3. Repository layer | Every repository function *requires* a `WorkspaceContext` argument and adds `workspace_id = ctx.workspace_id` to every query — no "unscoped" query functions exist for workspace tables |
| 4. AI retrieval | The search tool reads `workspace_id` from the server-side context, never from the model or the client |
| 5. Database constraints | Composite FKs (§4.3) make cross-workspace links impossible |
| 6. Row-Level Security | RLS **enabled on every table**, with **no policies for `anon`/`authenticated`** roles → the browser can't read tables even with a valid token. The backend uses a dedicated DB role. |
| 7. Storage | Private bucket; object paths start with `{user_id}/{workspace_id}/`; only signed URLs issued by the backend after ownership checks |
| 8. Tests | Automated "two users" tests: user B must get 404 for every user A resource, and retrieval must never return user A chunks |

### 4.2 Why not rely on RLS alone?
RLS is excellent when the browser talks directly to the database. In SelfriseMind, the browser talks to FastAPI, and FastAPI uses a privileged connection, which bypasses RLS. So **the backend's authorization layer is the main guard**, and RLS is a safety net that blocks any accidental direct access. (Optional later hardening: run backend queries as a restricted role that sets the user id per transaction so RLS policies also apply to backend queries.)

### 4.3 Composite foreign key pattern (example)

```sql
-- Parent exposes (id, workspace_id) as a unique pair
ALTER TABLE assessments ADD CONSTRAINT uq_assessments_id_ws UNIQUE (id, workspace_id);

-- Child must reference both, so its workspace_id can never differ from the parent's
ALTER TABLE questions
  ADD CONSTRAINT fk_questions_assessment
  FOREIGN KEY (assessment_id, workspace_id)
  REFERENCES assessments (id, workspace_id) ON DELETE CASCADE;
```

---

## 5. Indexing Summary

| Table | Index | Purpose |
|---|---|---|
| workspaces | `(owner_id, status) WHERE deleted_at IS NULL` | list my workspaces |
| materials | `(workspace_id, material_category) WHERE deleted_at IS NULL` | materials page |
| document_pages | UQ `(material_id, page_number)` | page lookup |
| document_chunks | HNSW `embedding vector_cosine_ops` | semantic search |
| document_chunks | GIN `content_tsv`; B-tree `(workspace_id, material_id)` | keyword search + scoping |
| topics | `(workspace_id, parent_topic_id, order_index)` | tree rendering |
| messages | `(conversation_id, created_at)` | chat history |
| assessments | `(workspace_id, assessment_type, created_at DESC)` | test lists |
| test_attempts | `(workspace_id, user_id, submitted_at DESC)` | history & latest score |
| answer_evaluations | `(workspace_id, topic_id, created_at DESC)` | topic analytics |
| topic_mastery | UQ `(user_id, topic_id)`; `(workspace_id, mastery_level)` | weak areas |
| revision_items | partial UQ active de-dup; `(workspace_id, user_id, status, priority DESC)` | revision queue |
| study_tasks | `(workspace_id, scheduled_date)` | today's plan |
| analytics_daily_snapshots | UQ `(workspace_id, user_id, snapshot_date)` | charts |
| learning_events | `(workspace_id, occurred_at DESC)` | history timeline |
| ai_runs | `(user_id, created_at DESC)` | cost per user |
| processing_jobs | `(subject_type, subject_id)` | status polling |

> HNSW + `WHERE workspace_id = …` note: with many workspaces, pgvector may scan extra candidates. Use pgvector's iterative index scan setting (0.8+) or raise `hnsw.ef_search`; if a single workspace is small, an exact (non-index) search within the workspace is also fast. Benchmark during the Document Intelligence phase.

---

## 6. ER Diagrams (Mermaid)

The full schema is split into three diagrams for readability. Only key columns are shown.

### 6.1 Identity, Workspaces, Materials & AI Teacher

```mermaid
erDiagram
    users ||--|| user_profiles : has
    users ||--o{ user_consents : gives
    users ||--o{ workspaces : owns
    subjects |o--o{ workspaces : "primary subject"
    workspaces ||--|| workspace_settings : configures
    workspaces ||--o{ materials : contains
    materials ||--o{ document_pages : "split into"
    materials ||--o{ document_chunks : "indexed as"
    workspaces ||--o{ topics : organizes
    topics |o--o{ topics : "parent of"
    topics ||--o{ topic_sources : "appears in"
    materials ||--o{ topic_sources : covers
    topics |o--o{ document_chunks : tags
    workspaces ||--o{ processing_jobs : runs
    workspaces ||--o{ conversations : holds
    conversations ||--o{ messages : contains
    messages ||--o{ message_citations : cites
    document_chunks |o--o{ message_citations : "cited by"

    users {
        uuid id PK
        text email
        text role
        text account_status
    }
    user_profiles {
        uuid user_id PK
        text display_name
        text age_group
        text preferred_language
    }
    user_consents {
        uuid id PK
        uuid user_id FK
        text consent_type
    }
    subjects {
        uuid id PK
        text slug
        boolean is_featured
    }
    workspaces {
        uuid id PK
        uuid owner_id FK
        uuid primary_subject_id FK
        text name
        text subject_status
    }
    workspace_settings {
        uuid workspace_id PK
        text answer_mode
        smallint daily_study_minutes
    }
    materials {
        uuid id PK
        uuid workspace_id FK
        text material_category
        text material_type
        text processing_status
    }
    document_pages {
        uuid id PK
        uuid material_id FK
        uuid workspace_id FK
        int page_number
        numeric extraction_confidence
    }
    document_chunks {
        uuid id PK
        uuid workspace_id FK
        uuid material_id FK
        uuid topic_id FK
        vector embedding
    }
    topics {
        uuid id PK
        uuid workspace_id FK
        uuid parent_topic_id FK
        text topic_type
    }
    topic_sources {
        uuid topic_id PK
        uuid material_id PK
        int start_page
    }
    processing_jobs {
        uuid id PK
        uuid workspace_id FK
        text job_type
        text status
    }
    conversations {
        uuid id PK
        uuid workspace_id FK
        uuid user_id FK
    }
    messages {
        uuid id PK
        uuid conversation_id FK
        text role
        text grounding_status
    }
    message_citations {
        uuid id PK
        uuid message_id FK
        uuid chunk_id FK
        int page_number
    }
```

### 6.2 Assessments, Evaluation & Mastery

```mermaid
erDiagram
    workspaces ||--o{ test_patterns : stores
    materials |o--o{ test_patterns : "analyzed from"
    workspaces ||--o{ assessments : has
    test_patterns |o--o{ assessments : shapes
    assessments ||--o{ assessment_topics : covers
    topics ||--o{ assessment_topics : "covered by"
    assessments ||--o{ questions : contains
    topics |o--o{ questions : tests
    questions ||--o{ question_options : offers
    questions ||--|| answer_keys : "answered by"
    questions ||--o{ question_sources : "built from"
    document_chunks |o--o{ question_sources : supports
    assessments ||--o{ test_attempts : "attempted as"
    users ||--o{ test_attempts : makes
    test_attempts ||--o{ submitted_answers : includes
    questions ||--o{ submitted_answers : "answered in"
    submitted_answers ||--o{ answer_evaluations : "graded by"
    users ||--o{ topic_mastery : tracks
    topics ||--o{ topic_mastery : "measured by"

    test_patterns {
        uuid id PK
        uuid workspace_id FK
        text origin
        jsonb pattern_spec
    }
    assessments {
        uuid id PK
        uuid workspace_id FK
        text assessment_type
        text status
        numeric total_marks
    }
    assessment_topics {
        uuid assessment_id PK
        uuid topic_id PK
    }
    questions {
        uuid id PK
        uuid assessment_id FK
        uuid topic_id FK
        text question_type
        numeric marks
    }
    question_options {
        uuid id PK
        uuid question_id FK
        text label
    }
    answer_keys {
        uuid question_id PK
        uuid correct_option_id FK
        jsonb expected_points
        jsonb rubric
    }
    question_sources {
        uuid id PK
        uuid question_id FK
        uuid chunk_id FK
    }
    test_attempts {
        uuid id PK
        uuid assessment_id FK
        uuid user_id FK
        int attempt_number
        text status
        numeric score
    }
    submitted_answers {
        uuid id PK
        uuid attempt_id FK
        uuid question_id FK
        text answer_text
    }
    answer_evaluations {
        uuid id PK
        uuid submitted_answer_id FK
        smallint version
        text result
        numeric awarded_marks
        numeric confidence
    }
    topic_mastery {
        uuid id PK
        uuid user_id FK
        uuid topic_id FK
        numeric mastery_score
        text mastery_level
    }
```

### 6.3 Revision, Study Plans, Analytics & Operations

```mermaid
erDiagram
    workspaces ||--o{ revision_items : queues
    topics |o--o{ revision_items : "weak in"
    test_attempts |o--o{ revision_items : triggers
    answer_evaluations |o--o{ revision_items : "source mistake"
    revision_items ||--o{ revision_events : "history of"
    test_attempts |o--o{ revision_events : "practice attempt"
    revision_items |o--o{ assessments : "practiced by"
    workspaces ||--o{ study_plans : plans
    study_plans ||--o{ study_tasks : schedules
    topics |o--o{ study_tasks : targets
    revision_items |o--o{ study_tasks : "scheduled as"
    workspaces ||--o{ learning_sessions : logs
    workspaces ||--o{ learning_events : records
    workspaces ||--o{ analytics_daily_snapshots : summarizes
    users ||--o{ ai_runs : incurs
    users ||--o{ usage_counters : consumes
    users ||--o{ point_transactions : earns
    users ||--o{ user_achievements : unlocks
    achievements ||--o{ user_achievements : "awarded as"

    revision_items {
        uuid id PK
        uuid workspace_id FK
        uuid topic_id FK
        text item_type
        text concept_key
        text status
    }
    revision_events {
        uuid id PK
        uuid revision_item_id FK
        text event_type
        uuid related_attempt_id FK
    }
    study_plans {
        uuid id PK
        uuid workspace_id FK
        int version
        text status
    }
    study_tasks {
        uuid id PK
        uuid study_plan_id FK
        uuid topic_id FK
        date scheduled_date
        text status
    }
    learning_sessions {
        uuid id PK
        uuid workspace_id FK
        int active_seconds
    }
    learning_events {
        bigint id PK
        uuid workspace_id FK
        text event_type
    }
    analytics_daily_snapshots {
        uuid id PK
        uuid workspace_id FK
        date snapshot_date
    }
    ai_runs {
        uuid id PK
        uuid user_id FK
        text agent_name
        numeric cost_usd
    }
    usage_counters {
        uuid user_id PK
        date period_date PK
        text metric PK
    }
    achievements {
        uuid id PK
        text code
    }
    user_achievements {
        uuid id PK
        uuid user_id FK
        uuid achievement_id FK
    }
    point_transactions {
        uuid id PK
        uuid user_id FK
        int points
    }
```

---

## 7. Mapping to the SAD Entities

| SAD entity | This design | Change |
|---|---|---|
| users, user_profiles | same | `users.id` = Supabase auth id; age stored as range |
| workspaces, workspace_settings | same | typed settings columns + jsonb for extras |
| materials | same | + category/type split, checksum, attestation, status values |
| document_pages | same | + `corrected_text`, `needs_review`, page image |
| topics | same | + `topic_sources` join table (multi-material topics) |
| document_chunks | same | + `topic_id`, `content_tsv`, `embedding_model`, page ranges |
| conversations, messages | same | + `message_citations` instead of jsonb `source_references` |
| assessments, questions | same | + options, hidden `answer_keys`, sources, topics join |
| test_attempts, submitted_answers | same | + statuses, server deadline, `answer_evaluations` table (versioned) |
| revision_items | same | + item types, de-dup key, reopen counters |
| revision_attempts | **replaced** | by `test_attempts` (type `revision`) + `revision_events` |
| study_plans, study_tasks | same | + versioning, rationale, links to revision/assessment |
| achievements, user_achievements | same | + points ledger, streaks (Phase 2) |
| *(new)* | `subjects`, `user_consents`, `processing_jobs`, `topic_mastery`, `learning_sessions`, `learning_events`, `analytics_daily_snapshots`, `test_patterns`, `ai_runs`, `usage_counters`, `audit_logs`, `voice_interactions` | fill PRD gaps |

---

## 8. Data Retention & Deletion (proposal, see G-15)

| Data | Retention |
|---|---|
| Material deleted by user | Soft-deleted immediately (hidden + excluded from retrieval); file, pages, chunks purged by job within 24 h |
| Workspace deleted | Soft delete; purge after 30 days (undo possible in that window) |
| Account deleted | Status `pending_deletion` → full purge (DB rows + storage) after 30 days; audit log keeps a minimal record |
| Voice audio | Auto-deleted after 30 days (`expires_at`) |
| Test attempts / evaluations / revision history | Kept for the life of the workspace (PRD: never overwrite) |
| `ai_runs` | 12 months, then aggregated |
