# SelfriseMind — API Specification (v1, proposed)

**Backend:** FastAPI · **Style:** REST + JSON · **Base URL:** `https://api.<domain>/api/v1`
**Status:** Contract proposal for approval. The final machine-readable version will be FastAPI's auto-generated **OpenAPI** document; the frontend generates its TypeScript types from it.

> **Beginner note:** An *API endpoint* is a URL the frontend calls to ask the backend to do something. The *HTTP method* says what kind of action: `GET` = read, `POST` = create / start an action, `PATCH` = partly update, `PUT` = replace/save, `DELETE` = remove.

---

## 1. Conventions

### 1.1 Authorization levels

| Label | Meaning |
|---|---|
| **Public** | No login needed |
| **User** | Valid Supabase JWT in `Authorization: Bearer <token>`; account `active` |
| **Owner** | **User** + the `{workspace_id}` in the URL belongs to that user (checked on the server for every request; non-owners receive `404`) |
| **Admin** | **User** with `role = admin` (internal tools only) |

The backend **never trusts** a user id or workspace id sent in a request body — identity comes only from the verified token, and workspace ownership from the database.

### 1.2 Response formats

**Success (single object):** the object itself.
**Success (list):**
```json
{ "items": [ ... ], "next_cursor": "eyJpZCI6...", "has_more": true }
```
Pagination: `?limit=20&cursor=<next_cursor>` (cursor-based; max limit 100).

**Error (all endpoints):**
```json
{
  "error": {
    "code": "WORKSPACE_NOT_FOUND",
    "message": "Workspace not found.",
    "details": { },
    "request_id": "req_01J..."
  }
}
```

| HTTP | When |
|---|---|
| 400 | Malformed request |
| 401 | Missing/invalid/expired token |
| 403 | Account suspended, or action not allowed (e.g. consent missing) |
| 404 | Resource doesn't exist **or isn't yours** |
| 409 | Conflict (duplicate upload, attempt already submitted) |
| 413 | File too large |
| 422 | Validation error (field-level details) |
| 429 | Rate limit or usage quota exceeded (`Retry-After` header) |
| 500 / 503 | Server / AI provider failure (safe message, no internals) |

### 1.3 Long-running operations (async job pattern)
Operations that take longer than a few seconds return **`202 Accepted`** with a job:
```json
{ "job": { "id": "job_uuid", "status": "queued", "status_url": "/api/v1/jobs/job_uuid" }, "resource_id": "uuid" }
```
The frontend polls `GET /jobs/{id}` (every 2–3 s, TanStack Query) until `succeeded` / `failed`.

### 1.4 Streaming (AI Teacher)
Chat responses stream with **Server-Sent Events** (`Content-Type: text/event-stream`):
```text
event: meta      data: {"message_id":"...","conversation_id":"..."}
event: token     data: {"text":"Newton's second law states "}
event: citation  data: {"material_id":"...","page_number":42,"snippet":"F = ma ..."}
event: done      data: {"grounding_status":"grounded","usage":{"remaining_today":37}}
event: error     data: {"code":"AI_UNAVAILABLE","message":"..."}
```

### 1.5 Other rules
- **Idempotency:** `POST` endpoints that start costly work accept `Idempotency-Key: <uuid>`; a repeated key returns the original result instead of starting a duplicate job.
- **Rate limits (initial proposal):** 60 req/min per user general; 10 AI generation req/min; plus daily usage quotas (`usage_counters`) once G-01 is decided. Quota info returned in `X-Usage-Remaining` header on AI endpoints.
- **Request ID:** every response includes `X-Request-ID` for debugging.
- **Timestamps:** ISO-8601 UTC. **IDs:** UUID strings.
- **Versioning:** breaking changes → `/api/v2`; additive changes allowed in v1.
- **CORS:** only the frontend origins (prod + Vercel preview pattern).

---

## 2. Authentication & Account

Sign-up, login, logout, password reset and Google sign-in are handled **by Supabase Auth directly from the frontend** (supabase-js). The backend does not receive passwords. Backend endpoints:

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/auth/me` | Return current user; creates the app `users` row on first call | User |
| POST | `/auth/consents` | Record acceptance of terms/privacy/guardian consent | User |
| POST | `/account/deletion` | Request account deletion (30-day grace) | User |
| DELETE | `/account/deletion` | Cancel pending deletion | User |
| GET | `/account/export` | Export personal data (Phase 2) | User |

**GET `/auth/me` → 200**
```json
{
  "id": "uuid", "email": "ali@example.com", "role": "learner",
  "account_status": "active",
  "onboarding_completed": false,
  "consents_required": ["terms", "privacy"],
  "profile": { "display_name": "Ali", "preferred_language": "roman_ur" }
}
```

**POST `/auth/consents`**
Request: `{ "consents": [ { "type": "terms", "document_version": "terms-2026-12", "granted": true } ] }`
Response 201: `{ "recorded": 2 }`

**POST `/account/deletion`** Request: `{ "confirm_email": "ali@example.com", "reason": "optional" }` → 202 `{ "status": "pending_deletion", "purge_after": "2027-01-01T00:00:00Z" }`

---

## 3. User Profile

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/profile` | Get profile | User |
| PATCH | `/profile` | Update profile / complete onboarding | User |

**PATCH `/profile`**
Request (all optional):
```json
{
  "display_name": "Ali",
  "age_group": "13_17",
  "education_level": "matric",
  "preferred_language": "ur",
  "timezone": "Asia/Karachi",
  "learning_preferences": { "explanation_style": "examples_first" },
  "complete_onboarding": true
}
```
Response 200: full profile object.
Validation: languages from supported list; if `age_group = under_13` and the guardian-consent policy requires it, response `403 GUARDIAN_CONSENT_REQUIRED` (policy G-13 pending).

---

## 4. Subjects & Dashboard

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/subjects?featured=true&q=phy` | Featured + discovered subjects (Explore Subjects) | User |
| GET | `/dashboard` | Cross-workspace home: workspaces, today's tasks, upcoming revision, recent results, continue-learning | User |

**GET `/dashboard` → 200**
```json
{
  "workspaces": [ { "id": "uuid", "name": "Physics – Class 10", "progress_pct": 34, "last_activity_at": "..." } ],
  "today_tasks": [ { "id": "uuid", "workspace_id": "uuid", "title": "Learn: Newton's 2nd law", "task_type": "learn", "estimated_minutes": 25, "status": "pending" } ],
  "upcoming_revision": [ { "id": "uuid", "workspace_id": "uuid", "title": "Units & conversions", "status": "needs_practice" } ],
  "recent_results": [ { "attempt_id": "uuid", "assessment_title": "Chapter 3 Test", "percentage": 72.5, "submitted_at": "..." } ],
  "continue_learning": { "workspace_id": "uuid", "conversation_id": "uuid", "topic_title": "Friction" },
  "streak": null
}
```

---

## 5. Learning Workspaces

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/workspaces?status=active` | List my workspaces | User |
| POST | `/workspaces` | Create workspace | User |
| GET | `/workspaces/{workspace_id}` | Workspace details + summary counts | Owner |
| PATCH | `/workspaces/{workspace_id}` | Rename, goal, target date, archive/unarchive | Owner |
| DELETE | `/workspaces/{workspace_id}` | Soft delete (30-day undo) | Owner |
| POST | `/workspaces/{workspace_id}/restore` | Undo delete | Owner |
| GET | `/workspaces/{workspace_id}/settings` | Get settings | Owner |
| PATCH | `/workspaces/{workspace_id}/settings` | Update answer mode, language, daily minutes, study days | Owner |
| POST | `/workspaces/{workspace_id}/subject/confirm` | Confirm or correct the detected subject | Owner |

**POST `/workspaces`**
Request:
```json
{ "name": "English – Grammar Book", "description": "Class 9", "subject_id": null, "learning_goal": "Pass board exam with A+", "target_date": "2027-03-15" }
```
Response 201:
```json
{ "id": "uuid", "name": "English – Grammar Book", "subject": null, "subject_status": "pending", "status": "active", "created_at": "..." }
```

**GET `/workspaces/{workspace_id}` → 200**
```json
{
  "id": "uuid", "name": "...", "description": "...",
  "subject": { "id": "uuid", "name": "English" }, "subject_status": "confirmed",
  "learning_goal": "...", "target_date": "2027-03-15",
  "counts": { "materials": 3, "topics": 42, "open_revision_items": 7, "tests_taken": 5 },
  "readiness": { "materials_ready": true, "diagnostic_done": false, "active_plan": false }
}
```

**POST `/workspaces/{workspace_id}/subject/confirm`**
Request: `{ "subject_id": "uuid" }` **or** `{ "new_subject_name": "Sarf and Nahw" }` → 200 workspace object.

**PATCH `/workspaces/{workspace_id}/settings`**
Request: `{ "answer_mode": "source_only", "explanation_language": "roman_ur", "daily_study_minutes": 45, "study_days": [1,2,3,4,5] }` → 200 settings.

---

## 6. Material Uploads

Upload uses a **3-step signed-URL flow** (file goes directly from browser to Supabase Storage):

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant API as FastAPI
    participant ST as Supabase Storage
    participant WK as Worker
    FE->>API: POST /materials (metadata, size, type, attestation)
    API-->>FE: 201 material_id + signed upload URL
    FE->>ST: PUT file to signed URL
    FE->>API: POST /materials/{id}/upload-complete
    API->>ST: verify object exists, size, magic bytes
    API->>WK: enqueue document_ingestion job
    API-->>FE: 202 job
    FE->>API: GET /jobs/{id} (poll)
```

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/workspaces/{workspace_id}/materials` | Register a file upload; returns signed upload URL | Owner |
| POST | `/workspaces/{workspace_id}/materials/{material_id}/upload-complete` | Confirm upload, start processing | Owner |
| POST | `/workspaces/{workspace_id}/materials/from-url` | Add a public educational URL (proposed Phase 2, G-18) | Owner |
| GET | `/workspaces/{workspace_id}/materials?category=learning` | List materials | Owner |
| GET | `/workspaces/{workspace_id}/materials/{material_id}` | Material details | Owner |
| PATCH | `/workspaces/{workspace_id}/materials/{material_id}` | Rename, change type/category | Owner |
| GET | `/workspaces/{workspace_id}/materials/{material_id}/download-url` | Short-lived signed download URL | Owner |
| DELETE | `/workspaces/{workspace_id}/materials/{material_id}` | Delete material (+ its pages/chunks) | Owner |

**POST `/workspaces/{workspace_id}/materials`**
Request:
```json
{
  "title": "Physics Class 10 Textbook",
  "material_category": "learning",
  "material_type": "book",
  "filename": "physics10.pdf",
  "mime_type": "application/pdf",
  "file_size_bytes": 24800000,
  "checksum_sha256": "ab12...",
  "copyright_attested": true
}
```
Response 201:
```json
{ "material_id": "uuid", "upload": { "url": "https://<supabase>/storage/v1/upload/sign/...", "method": "PUT", "expires_in": 600 } }
```
Errors: `413 FILE_TOO_LARGE`, `422 UNSUPPORTED_FILE_TYPE`, `409 DUPLICATE_MATERIAL` (same checksum in workspace), `429 QUOTA_EXCEEDED`.

**POST `.../materials/{material_id}/upload-complete`** → 202 job (see §1.3). Errors: `409 UPLOAD_NOT_FOUND`, `422 FILE_CONTENT_MISMATCH`.

**POST `.../materials/from-url`** Request: `{ "url": "https://...", "title": "...", "material_type": "study_guide", "copyright_attested": true }` → 202 job. Server enforces SSRF protections.

---

## 7. Document Processing

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/jobs/{job_id}` | Status of any background job | User (job owner) |
| GET | `/workspaces/{workspace_id}/materials/{material_id}/status` | Processing status shortcut | Owner |
| POST | `/workspaces/{workspace_id}/materials/{material_id}/retry` | Retry failed processing | Owner |
| GET | `/workspaces/{workspace_id}/materials/{material_id}/pages?from=1&to=20` | Extracted text per page (+ confidence, preview URL) | Owner |
| PATCH | `/workspaces/{workspace_id}/materials/{material_id}/pages/{page_number}` | Correct extracted text → re-index that page | Owner |
| GET | `/workspaces/{workspace_id}/topics` | Topic tree (chapters → topics) | Owner |
| POST | `/workspaces/{workspace_id}/topics` | Add a topic manually | Owner |
| PATCH | `/workspaces/{workspace_id}/topics/{topic_id}` | Rename, move (parent), reorder | Owner |
| DELETE | `/workspaces/{workspace_id}/topics/{topic_id}` | Remove topic (soft) | Owner |
| POST | `/workspaces/{workspace_id}/topics/confirm` | Learner confirms detected structure | Owner |
| GET | `/workspaces/{workspace_id}/search?q=...&material_id=` | Search uploaded documents (hybrid search) | Owner |

**GET `/jobs/{job_id}` → 200**
```json
{
  "id": "uuid", "job_type": "document_ingestion", "status": "running",
  "current_step": "ocr", "progress_pct": 46,
  "steps": [ {"name":"validate","status":"done"}, {"name":"extract","status":"done"}, {"name":"ocr","status":"running"}, {"name":"structure","status":"pending"}, {"name":"classify","status":"pending"}, {"name":"index","status":"pending"} ],
  "error": null, "subject": { "type": "material", "id": "uuid" },
  "queued_at": "...", "started_at": "...", "finished_at": null
}
```

**GET `.../materials/{material_id}/status` → 200**
```json
{
  "processing_status": "needs_review",
  "page_count": 212, "pages_low_confidence": 9,
  "subject_suggestion": { "subject": "Physics", "confidence": 0.62, "needs_confirmation": true, "alternatives": ["General Science"] },
  "topics_detected": 38, "job_id": "uuid"
}
```

**GET `.../pages` → 200**
```json
{ "items": [ { "page_number": 14, "text": "...", "is_corrected": false, "confidence": 0.71, "needs_review": true, "method": "vision_ocr", "preview_url": "https://signed..." } ], "next_cursor": null, "has_more": false }
```

**PATCH `.../pages/{page_number}`** Request: `{ "corrected_text": "..." }` → 202 job (`material_reindex`).

**GET `/workspaces/{workspace_id}/topics` → 200**
```json
{ "items": [ { "id": "uuid", "title": "Chapter 3: Force and Motion", "topic_type": "chapter", "order_index": 3, "is_confirmed": true, "mastery_level": "developing",
  "sources": [ { "material_id": "uuid", "start_page": 41, "end_page": 66 } ],
  "children": [ { "id": "uuid", "title": "Newton's Laws", "topic_type": "topic", "children": [] } ] } ] }
```

**POST `/workspaces/{workspace_id}/topics/confirm`** Request: `{ "topic_ids": ["uuid", "..."] }` or `{ "confirm_all": true }` → 200 `{ "confirmed": 38 }`.

**GET `/workspaces/{workspace_id}/search?q=friction`** → 200 `{ "items": [ { "chunk_id": "uuid", "material_id": "uuid", "material_title": "...", "page_start": 52, "page_end": 52, "heading_path": "Ch 3 › Friction", "snippet": "...", "score": 0.82 } ] }`

---

## 8. AI Teacher

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/workspaces/{workspace_id}/conversations` | Start a conversation (optionally focused on a topic or revision item) | Owner |
| GET | `/workspaces/{workspace_id}/conversations` | List conversations | Owner |
| GET | `/workspaces/{workspace_id}/conversations/{conversation_id}` | Conversation + messages (paginated) | Owner |
| PATCH | `/workspaces/{workspace_id}/conversations/{conversation_id}` | Rename / archive | Owner |
| DELETE | `/workspaces/{workspace_id}/conversations/{conversation_id}` | Delete conversation | Owner |
| POST | `/workspaces/{workspace_id}/conversations/{conversation_id}/messages` | Send a message / learning action → **SSE stream** | Owner |
| POST | `/workspaces/{workspace_id}/messages/{message_id}/feedback` | Thumbs up/down + comment | Owner |

**POST `/workspaces/{workspace_id}/conversations`**
Request: `{ "topic_id": "uuid|null", "revision_item_id": "uuid|null", "title": null }` → 201 `{ "id": "uuid", "title": null, "mode": "teacher", "created_at": "..." }`

**POST `.../conversations/{conversation_id}/messages`** (SSE response)
Request:
```json
{
  "content": "Mujhe Newton ka second law simple tareeqay se samjhao",
  "learning_action": "simplify",
  "language": "roman_ur",
  "page_context": { "material_id": "uuid", "page_number": 52 },
  "input_mode": "text"
}
```
- `learning_action` ∈ `ask_book | explain_page | teach_again | explain_examples | simplify | test_understanding | free_chat` (PRD §5.1).
- `explain_page` requires `page_context`.
- `test_understanding` returns a short quiz: the `done` event includes `{ "assessment_id": "uuid" }` (an `understanding_check` assessment, answered via §9 endpoints).
- `teach_again` re-explains the previous answer with a different approach (uses conversation history).

Stream events: see §1.4. Final stored assistant message:
```json
{
  "id": "uuid", "role": "assistant", "content": "Markdown ...",
  "grounding_status": "partially_grounded",
  "citations": [ { "material_id": "uuid", "material_title": "Physics 10", "page_number": 52, "snippet": "..." } ],
  "general_knowledge_note": "The real-life cricket example is from general knowledge, not your book.",
  "created_at": "..."
}
```
Errors: `429 QUOTA_EXCEEDED`, `409 MATERIALS_NOT_READY` (no ready material in workspace), `503 AI_UNAVAILABLE`.

**POST `/workspaces/{workspace_id}/messages/{message_id}/feedback`** Request: `{ "rating": 1, "comment": "Very clear" }` → 204.

---

## 9. Assessment & Testing

### 9.1 Generation

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/workspaces/{workspace_id}/assessments/diagnostic` | Generate initial diagnostic assessment | Owner |
| GET | `/workspaces/{workspace_id}/activities/recommendations` | Get subject-aware recommended & all available activity formats for a scope | Owner |
| GET | `/workspaces/{workspace_id}/materials/{material_id}/chapters` | Book chapter hub summary (progress, vocab count, revision & activity counts) | Owner |
| GET / POST / PATCH / DELETE | `/workspaces/{workspace_id}/quarters` | Manage configurable chapter-to-quarter groupings | Owner |
| GET / POST / PATCH / DELETE | `/workspaces/{workspace_id}/vocabulary` | Manage chapter/book vocabulary & word meanings | Owner |
| POST | `/workspaces/{workspace_id}/assessments` | Generate an activity set or test (`concept`, `topic`, `chapter`, `multi_chapter`, `complete_book`, `quarter`; Phase 2: `surprise` / `exam_simulation`) | Owner |
| GET | `/workspaces/{workspace_id}/assessments?type=chapter` | List assessments | Owner |
| GET | `/workspaces/{workspace_id}/assessments/{assessment_id}` | Assessment details (questions **without answers**; hidden if surprise and not started) | Owner |
| DELETE | `/workspaces/{workspace_id}/assessments/{assessment_id}` | Archive (attempt history kept) | Owner |

**POST `.../assessments/diagnostic`** Request: `{ "max_questions": 20, "topic_ids": null }` → 202 job + `resource_id` = assessment id.

**POST `/workspaces/{workspace_id}/assessments`**
Request:
```json
{
  "assessment_type": "chapter",
  "scope_type": "chapter",
  "scope_ids": ["uuid"],
  "quarter_id": null,
  "title": "Chapter 3 Practice",
  "material_ids": null,
  "quantity_mode": "user_defined",
  "activity_mix": [
    { "activity_type": "mcq", "count": 10, "marks_each": 1 },
    { "activity_type": "short", "count": 5, "marks_each": 3 },
    { "activity_type": "give_reasons", "count": 2, "marks_each": 3 }
  ],
  "difficulty": "medium",
  "duration_minutes": 60,
  "test_pattern_id": null,
  "language": "en"
}
```
Validation: learners may select any registered `activity_type`; if a selected format is unsuitable or unsupported for the scope, the response includes non-fatal `warnings[]` (or `422` when content cannot produce reliable items) and coverage metadata instead of silently generating irrelevant activities. `exam_simulation` / `surprise` remain rejected with `422 FEATURE_NOT_AVAILABLE` until Phase 2.
Response: 202 job + `resource_id`.

**GET `.../assessments/{assessment_id}` → 200**
```json
{
  "id": "uuid", "assessment_type": "chapter", "title": "Chapter 3 Test", "status": "ready",
  "difficulty": "medium", "total_marks": 35, "duration_minutes": 60,
  "topics": [ { "id": "uuid", "title": "Force and Motion" } ],
  "questions": [
    { "id": "uuid", "order_index": 1, "section_label": "Section A", "question_type": "mcq", "question_text": "SI unit of force is:", "marks": 1, "difficulty": "easy",
      "options": [ { "id": "uuid", "label": "A", "text": "Joule" }, { "id": "uuid", "label": "B", "text": "Newton" } ] }
  ],
  "attempts": [ { "id": "uuid", "attempt_number": 1, "status": "evaluated", "percentage": 68.6 } ]
}
```

### 9.2 Test Patterns

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/workspaces/{workspace_id}/test-patterns/analyze` | Analyze an uploaded past/sample paper into a pattern (Test Pattern Agent) | Owner |
| POST | `/workspaces/{workspace_id}/test-patterns/discover` | Search the internet for a public exam pattern (**Phase 2**) | Owner |
| GET | `/workspaces/{workspace_id}/test-patterns` | List patterns | Owner |
| GET / PATCH / DELETE | `/workspaces/{workspace_id}/test-patterns/{pattern_id}` | View / edit / remove pattern | Owner |

**POST `.../test-patterns/analyze`** Request: `{ "material_id": "uuid" }` → 202 job. Result pattern:
```json
{ "id": "uuid", "name": "BISE Matric Physics (from 2024 paper)", "origin": "uploaded_paper",
  "pattern_spec": { "duration_minutes": 165, "total_marks": 75,
    "sections": [ { "label": "Section A – MCQs", "type": "mcq", "count": 12, "marks_each": 1, "attempt": 12 },
                  { "label": "Section B – Short", "type": "short", "count": 12, "marks_each": 2, "attempt": 8 } ] },
  "confidence": 0.84 }
```
**POST `.../test-patterns/discover`** Request: `{ "query": "Punjab board 10th class physics paper pattern" }` → 202 job; each result includes `source_url` and `source_retrieved_at` (PRD §5.5). If sources are inaccessible → result `{ "status": "not_found", "message": "Please upload the paper or pattern document." }`.

### 9.3 Attempts & Evaluation

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/workspaces/{workspace_id}/assessments/{assessment_id}/attempts` | Start a new attempt (retakes create new attempts) | Owner |
| GET | `/workspaces/{workspace_id}/attempts/{attempt_id}` | Attempt state; after evaluation includes results | Owner |
| PUT | `/workspaces/{workspace_id}/attempts/{attempt_id}/answers/{question_id}` | Save/autosave one answer | Owner |
| POST | `/workspaces/{workspace_id}/attempts/{attempt_id}/submit` | Submit → evaluation job | Owner |
| GET | `/workspaces/{workspace_id}/attempts?assessment_id=&type=` | Attempt history | Owner |
| POST | `/workspaces/{workspace_id}/evaluations/{evaluation_id}/flag` | Dispute an evaluation → re-evaluation with stronger model | Owner |

**POST `.../attempts`** → 201 `{ "id": "uuid", "attempt_number": 2, "status": "in_progress", "started_at": "...", "deadline_at": "...", "questions": [ ... same shape as 9.1 ... ] }`
Errors: `409 ATTEMPT_IN_PROGRESS` (returns existing attempt id).

**PUT `.../answers/{question_id}`** Request: `{ "answer_text": "F = ma ...", "answer_payload": null, "selected_option_id": null }` → 200 `{ "saved_at": "..." }`. Errors: `409 ATTEMPT_SUBMITTED`, `409 ATTEMPT_EXPIRED` (past `deadline_at` + grace). Note: flashcard self-ratings use `answer_payload` and remain separate from formal exam mastery scores.

**POST `.../submit`** (header `Idempotency-Key`) → 202 job (`attempt_evaluation`). MCQ/TF/fill-blank are graded instantly; written answers asynchronously.

**GET `.../attempts/{attempt_id}` (evaluated) → 200**
```json
{
  "id": "uuid", "status": "evaluated", "attempt_number": 2,
  "score": 24.5, "total_marks": 35, "percentage": 70.0, "needs_review": true,
  "previous_attempt": { "id": "uuid", "percentage": 57.1 },
  "results": [
    { "question_id": "uuid", "question_text": "...", "your_answer": "...",
      "evaluation": { "id": "uuid", "result": "partially_correct", "awarded_marks": 1.5, "max_marks": 3,
        "feedback": "You stated the formula but did not define the variables.",
        "suggested_answer": "...", "weak_concept": "Defining variables in F = ma",
        "confidence": 0.58, "needs_review": true,
        "sources": [ { "material_id": "uuid", "page_number": 52 } ] } }
  ],
  "topic_breakdown": [ { "topic_id": "uuid", "title": "Newton's Laws", "percentage": 60 } ],
  "revision_items_created": 3
}
```

**POST `.../evaluations/{evaluation_id}/flag`** Request: `{ "reason": "My answer matches the book's definition on page 52." }` → 202 job; a new evaluation version is created; original kept.

---

## 10. Revision Center

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/workspaces/{workspace_id}/revision-items?status=new,needs_practice,in_progress` | Active revision queue (sorted by priority) | Owner |
| GET | `/workspaces/{workspace_id}/revision-items/history` | Completed items (revision history) | Owner |
| GET | `/workspaces/{workspace_id}/revision-items/{item_id}` | Item detail: original mistake, explanation, sources, events | Owner |
| PATCH | `/workspaces/{workspace_id}/revision-items/{item_id}` | Change status / mark "Done" or "I'm Confident" | Owner |
| POST | `/workspaces/{workspace_id}/revision-items/{item_id}/practice` | Generate new practice questions on the same concept | Owner |
| POST | `/workspaces/{workspace_id}/revision-items/{item_id}/ask-teacher` | Open an AI Teacher conversation about this mistake | Owner |
| POST | `/workspaces/{workspace_id}/revision/topic-retest` | Retake a topic-based test for several weak items | Owner |

**GET `.../revision-items` → 200**
```json
{ "items": [ { "id": "uuid", "title": "Defining variables in F = ma", "item_type": "partial_answer",
  "topic": { "id": "uuid", "title": "Newton's Laws" }, "status": "needs_practice", "priority": 80,
  "occurrence_count": 2, "times_reopened": 1, "next_review_at": "...", "created_at": "..." } ],
  "counts": { "new": 3, "needs_practice": 4, "in_progress": 1 } }
```

**GET `.../revision-items/{item_id}` → 200** — item + `original_question`, `your_answer`, `feedback`, `correct_answer`, `explanation`, `sources[]`, `events[]` (from `revision_events`).

**PATCH `.../revision-items/{item_id}`** Request: `{ "status": "completed", "completion_reason": "learner_confident" }` or `{ "status": "in_progress" }` → 200 item. Completed items move to history (never deleted).

**POST `.../practice`** Request: `{ "question_count": 5, "difficulty": "medium", "activity_types": ["fill_blank", "short"] }` → 202 job → `revision`-type assessment, answered via §9.3. Passing (configurable, e.g. ≥ 80%) can auto-complete the item (`mastered_by_test`), supporting `weak_vocabulary` as well as concept/topic weaknesses.

**POST `.../ask-teacher`** → 201 `{ "conversation_id": "uuid" }` (conversation pre-loaded with the mistake context).

**POST `/workspaces/{workspace_id}/revision/topic-retest`** Request: `{ "revision_item_ids": ["uuid"], "question_count": 10 }` → 202 job.

---

## 11. Study Plans

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/workspaces/{workspace_id}/study-plans/generate` | Generate/regenerate a plan | Owner |
| GET | `/workspaces/{workspace_id}/study-plans/active` | Active plan summary + rationale | Owner |
| GET | `/workspaces/{workspace_id}/study-plans` | Plan versions history | Owner |
| GET | `/workspaces/{workspace_id}/study-plans/{plan_id}/tasks?from=2026-12-01&to=2026-12-07` | Daily/weekly tasks | Owner |
| PATCH | `/workspaces/{workspace_id}/study-tasks/{task_id}` | Complete, skip, reschedule a task | Owner |
| POST | `/workspaces/{workspace_id}/study-tasks` | Add a custom task | Owner |
| GET | `/today` | Today's tasks across all workspaces | User |
| GET | `/workspaces/{workspace_id}/next-recommendation` | "Recommend the next topic to study" | Owner |

**POST `.../study-plans/generate`**
Request:
```json
{ "goal": "Complete syllabus before March exam", "start_date": "2026-12-01", "end_date": "2027-03-01",
  "daily_minutes": 60, "study_days": [1,2,3,4,5,6], "reason": "user_request" }
```
→ 202 job. The new plan becomes `active`; previous plan becomes `superseded`. Tasks with `user_modified = true` are preserved where possible.

**GET `.../study-plans/active` → 200**
```json
{ "id": "uuid", "version": 3, "status": "active", "start_date": "...", "end_date": "...", "daily_minutes": 60,
  "rationale": "Your diagnostic showed weakness in Chapter 3, so it is scheduled first with extra practice.",
  "progress": { "tasks_total": 120, "tasks_completed": 34, "planned_vs_completed_this_week": { "planned": 10, "completed": 7 } },
  "incomplete_topics": [ { "id": "uuid", "title": "Work and Energy" } ] }
```

**PATCH `.../study-tasks/{task_id}`** Request: `{ "status": "completed" }` or `{ "scheduled_date": "2026-12-05" }` → 200 task.

**GET `.../next-recommendation` → 200** `{ "task_id": "uuid|null", "topic": { "id": "uuid", "title": "Friction" }, "action": "learn", "reason": "Next in plan; prerequisite 'Newton's Laws' is proficient." }`

---

## 12. Analytics

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/analytics/overview` | All-workspace summary (subject-wise performance, study time, consistency) | User |
| GET | `/workspaces/{workspace_id}/analytics/overview` | Workspace metrics (progress, latest score, completed/pending topics, weak areas, revision progress) | Owner |
| GET | `/workspaces/{workspace_id}/analytics/score-history?type=&from=&to=` | Score progression (all attempts) | Owner |
| GET | `/workspaces/{workspace_id}/analytics/topic-mastery` | Mastery per chapter/topic | Owner |
| GET | `/workspaces/{workspace_id}/analytics/activity?range=30d` | Study activity trend (daily) | Owner |
| GET | `/workspaces/{workspace_id}/analytics/insights` | AI-written summary of trends (Learning Analytics Agent; cached daily) | Owner |
| POST | `/activity/heartbeat` | Record active study time | User |

**GET `.../analytics/overview` → 200**
```json
{ "overall_progress_pct": 41, "latest_score": { "attempt_id": "uuid", "percentage": 70.0, "submitted_at": "..." },
  "topics": { "completed": 12, "pending": 26, "total": 38 },
  "weak_areas": [ { "topic_id": "uuid", "title": "Newton's Laws", "mastery_score": 38 } ],
  "revision": { "open": 8, "completed": 15, "completion_rate": 0.65 },
  "study_time": { "last_7_days_minutes": 310, "daily_average_minutes": 44 },
  "consistency": { "active_days_last_30": 19 } }
```

**GET `.../analytics/score-history` → 200** `{ "items": [ { "attempt_id": "uuid", "assessment_title": "...", "assessment_type": "chapter", "percentage": 57.1, "submitted_at": "..." } ] }`

**POST `/activity/heartbeat`** Request: `{ "workspace_id": "uuid", "activity_type": "teacher", "session_id": "uuid|null" }` (sent every 60 s while active; server verifies workspace ownership) → 200 `{ "session_id": "uuid" }`.

---

## 13. Voice Interaction (Product Phase 2)

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| POST | `/workspaces/{workspace_id}/voice/transcribe` | Speech-to-text (multipart audio, ≤ 60 s) | Owner |
| POST | `/workspaces/{workspace_id}/voice/speak` | Text-to-speech for a message or text | Owner |
| POST | `/workspaces/{workspace_id}/voice/pronunciation` | Pronunciation feedback (Phase 3) | Owner |

**POST `.../voice/transcribe`** — `multipart/form-data`: `audio` (webm/ogg/mp3/wav), `language_hint` (`ur`, `en`, `auto`).
Response 200: `{ "text": "Newton ka doosra qanoon kya hai?", "detected_language": "ur", "confidence": 0.88, "duration_ms": 4200 }`
The frontend then sends this text to the AI Teacher endpoint with `input_mode: "voice"`.

**POST `.../voice/speak`** Request: `{ "message_id": "uuid" }` or `{ "text": "...", "language": "ur" }`, `"voice": "female_1"` → 200 `{ "audio_url": "https://signed...", "expires_in": 600, "duration_ms": 18000 }`. Roman Urdu text is transliterated to Urdu script server-side before synthesis.

Errors: `413 AUDIO_TOO_LONG`, `422 UNSUPPORTED_AUDIO`, `429 QUOTA_EXCEEDED`.

---

## 14. Gamification (Product Phase 2)

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/gamification/summary` | Points, streak, recent badges | User |
| GET | `/gamification/achievements` | All achievements with earned/locked state | User |
| GET | `/gamification/challenges` | Current weekly challenges | User |

---

## 15. Admin (internal, minimal — G-03)

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/admin/jobs?status=failed` | Failed background jobs | Admin |
| POST | `/admin/jobs/{job_id}/retry` | Retry a job | Admin |
| GET | `/admin/usage?from=&to=` | AI cost and usage summary | Admin |
| PATCH | `/admin/users/{user_id}` | Suspend/reactivate account | Admin |

Admins **cannot** read learners' materials or conversations through these endpoints (privacy by design).

---

## 16. System

| Method | Endpoint | Purpose | Auth |
|---|---|---|---|
| GET | `/health` | Liveness check (for hosting platform) | Public |
| GET | `/health/ready` | DB + storage connectivity | Public (no details exposed) |
| GET | `/docs`, `/openapi.json` | API docs (disabled or protected in production) | Dev only |

---

## 17. Endpoint ↔ PRD/SAD Traceability

| SAD endpoint | New endpoint |
|---|---|
| `/auth/me` | `/auth/me` |
| `/workspaces`, `/workspaces/{id}` | same |
| `/materials/upload` | `/workspaces/{id}/materials` + `/upload-complete` (signed URL flow) |
| `/materials/{id}/status` | `/workspaces/{id}/materials/{mid}/status` + `/jobs/{id}` |
| `/materials/{id}/content` | `/workspaces/{id}/materials/{mid}/pages` |
| `/ai/teacher/chat` | `/workspaces/{id}/conversations/{cid}/messages` (SSE) |
| `/assessments/diagnostic` | `/workspaces/{id}/assessments/diagnostic` |
| `/tests/generate` | `/workspaces/{id}/assessments` |
| `/tests/{id}/submit` | `/workspaces/{id}/attempts/{aid}/submit` |
| `/attempts/{id}/results` | `/workspaces/{id}/attempts/{aid}` |
| `/revision`, `/revision/{id}/attempts` | `/workspaces/{id}/revision-items`, `.../practice` |
| `/study-plans` | `/workspaces/{id}/study-plans/...` |
| `/analytics/overview` | `/analytics/overview` + workspace analytics |
