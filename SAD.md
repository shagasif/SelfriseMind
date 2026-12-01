# SelfriseMind
## System Architecture Document (SAD)

**Product:** SelfriseMind  
**Tagline:** Rise Into Your Potential.  
**Document:** System Architecture Document  
**Version:** 1.0  
**Status:** Proposed Architecture  
**Market:** Pakistan – Initial Launch

---

# 1. Architecture Overview

## 1.1 Purpose

This document defines the technical architecture of SelfriseMind, an AI-powered personalized learning and examination platform.

It establishes how the frontend, backend, database, document-processing pipeline, AI orchestration system, and supporting services will communicate.

The architecture is designed to support:

- Personalized AI teaching.
- User-uploaded educational materials.
- Intelligent document processing.
- Diagnostic assessments.
- Smart examination generation.
- Automated answer evaluation.
- Revision and weakness recovery.
- Personalized study planning.
- Learning analytics.
- Voice-based learning.

## 1.2 Architectural Principles

The system will follow these principles:

1. Frontend and backend separation.
2. Modular and maintainable backend architecture.
3. API-first communication.
4. Secure user and workspace data isolation.
5. AI services separated from core business logic.
6. Reusable AI agents and workflows.
7. Source-grounded AI responses.
8. Background processing for heavy tasks.
9. Historical data preservation.
10. Scalability without unnecessary infrastructure complexity.

# 2. Recommended Technology Stack

The following stack is proposed for the initial implementation.

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | Next.js + React + TypeScript | Web application |
| UI Styling | Tailwind CSS | Responsive interface |
| Backend | Python + FastAPI | Business logic and APIs |
| Database | PostgreSQL | Structured application data |
| Vector Search | pgvector | Semantic document retrieval |
| Authentication | Supabase Auth | User authentication |
| File Storage | Supabase Storage | Uploaded documents |
| AI Integration | Provider-independent AI service layer | LLM integration |
| Document Processing | Python document-processing services | PDF, OCR and extraction |
| Background Jobs | Redis + Celery | Asynchronous processing |
| API Documentation | OpenAPI / Swagger | API documentation |
| Version Control | Git + GitHub | Source control |
| Design | Figma | UI/UX design |
| Frontend Deployment | Vercel | Frontend hosting |
| Backend Deployment | Container-based hosting | Backend hosting |

### Important Architecture Decision

Supabase will provide managed PostgreSQL, authentication, and file storage.

FastAPI will remain the independent application backend.

The frontend will communicate with FastAPI APIs rather than directly implementing business logic through the database.

Database access must be restricted to authorized backend operations and properly secured authentication flows.

# 3. High-Level System Architecture

The system will be divided into the following layers:

### Layer 1 – Presentation Layer

Responsible for everything the learner interacts with.

Components:

- Landing Page
- Registration and Login
- Dashboard
- Learning Workspaces
- Material Upload
- AI Teacher
- Smart Tests
- Revision Center
- Study Planner
- Performance Analytics
- Profile and Settings

### Layer 2 – API and Application Layer

FastAPI will receive frontend requests and coordinate application operations.

Responsibilities:

- Authentication verification
- User management
- Workspace management
- Material management
- Learning operations
- Test management
- Revision management
- Study-plan management
- Analytics requests

### Layer 3 – AI Orchestration Layer

Responsible for coordinating specialized AI tasks.

Components:

- Central Orchestrator
- Document Intelligence
- Subject Classification
- AI Teaching
- Assessment
- Question Generation
- Evaluation
- Revision and Recovery
- Study Planning
- Learning Analytics
- Voice Interaction

### Layer 4 – Data Layer

Responsible for persistent storage.

Components:

- PostgreSQL
- pgvector
- File Storage
- Learning History
- Assessment History
- Revision Records
- Document Metadata

### Layer 5 – External Services

Potential integrations:

- AI model providers
- Speech-to-text services
- Text-to-speech services
- OCR services
- Email and notification services
- Public educational information sources

# 4. Architecture Diagram

```mermaid
flowchart TB
    U[Student / Learner]

    subgraph FRONTEND[Frontend - Next.js]
        UI[Web Application]
        DASH[Dashboard]
        LEARN[Learning Workspace]
        TEST[Smart Tests]
        REV[Revision Center]
        ANALYTICS[Performance Analytics]
    end

    subgraph BACKEND[Backend - FastAPI]
        API[API Gateway / Routes]
        AUTH[Authentication & Authorization]
        WORKSPACE[Workspace Service]
        MATERIAL[Material Service]
        LEARNING[Learning Service]
        ASSESS[Assessment Service]
    end

    subgraph AI[AI Orchestration Layer]
        ORCH[Central AI Orchestrator]
        DOC[Document Intelligence]
        TEACH[AI Teaching Agent]
        QUESTION[Question Generation]
        EVAL[Evaluation Agent]
        REVAGENT[Revision Agent]
        PLAN[Study Planner]
        INSIGHT[Analytics Agent]
    end

    subgraph DATA[Data Layer]
        DB[(PostgreSQL)]
        VECTOR[(pgvector)]
        STORAGE[(File Storage)]
        REDIS[(Redis Queue)]
    end

    EXT[External AI / OCR / Voice Services]

    U --> UI
    UI --> DASH
    UI --> LEARN
    UI --> TEST
    UI --> REV
    UI --> ANALYTICS

    UI --> API
    API --> AUTH
    API --> WORKSPACE
    API --> MATERIAL
    API --> LEARNING
    API --> ASSESS

    MATERIAL --> STORAGE
    MATERIAL --> REDIS
    REDIS --> DOC

    LEARNING --> ORCH
    ASSESS --> ORCH

    ORCH --> TEACH
    ORCH --> QUESTION
    ORCH --> EVAL
    ORCH --> REVAGENT
    ORCH --> PLAN
    ORCH --> INSIGHT

    DOC --> VECTOR
    DOC --> DB
    TEACH --> VECTOR
    TEACH --> EXT
    QUESTION --> EXT
    EVAL --> EXT

    WORKSPACE --> DB
    MATERIAL --> DB
    ASSESS --> DB
    REVAGENT --> DB
    PLAN --> DB
    INSIGHT --> DB
```

# 5. Frontend Architecture

## 5.1 Technology

- Next.js
- React
- TypeScript
- Tailwind CSS
- Reusable component architecture

## 5.2 Frontend Structure

Proposed folder structure:

```text
frontend/
│
├── app/
│   ├── (public)/
│   │   ├── page.tsx
│   │   └── about/
│   │
│   ├── (auth)/
│   │   ├── login/
│   │   └── register/
│   │
│   └── (dashboard)/
│       ├── dashboard/
│       ├── workspaces/
│       ├── materials/
│       ├── ai-teacher/
│       ├── smart-tests/
│       ├── revision/
│       ├── study-plan/
│       └── analytics/
│
├── components/
│   ├── ui/
│   ├── layout/
│   ├── dashboard/
│   ├── learning/
│   ├── testing/
│   └── analytics/
│
├── services/
│   ├── api.ts
│   ├── auth.ts
│   └── workspace.ts
│
├── hooks/
├── types/
├── utils/
└── styles/
```

## 5.3 Frontend Responsibilities

- Render user interfaces.
- Manage client-side interactions.
- Validate form inputs.
- Display API responses.
- Upload documents.
- Display document-processing status.
- Present AI conversations.
- Display test results.
- Show historical analytics.
- Handle responsive layouts.

Frontend must not contain private AI API keys or sensitive business logic.

## 5.4 Design System

Brand colors:

| Color | Hex | Usage |
|---|---|---|
| Muted Plum | #633D55 | Primary brand |
| Mushroom | #D8C8C0 | Background |
| Muted Sage | #899B86 | Accent |

Additional tonal shades may be generated from these three core colors.

Design principles:

- Minimalist interface
- Clear information hierarchy
- Accessible contrast
- Consistent spacing
- Reusable components
- Desktop and mobile responsiveness
- Light and dark themes as a planned design capability

# 6. Backend Architecture

## 6.1 Technology

Python + FastAPI.

FastAPI will provide a modular backend with independently organized services and documented REST APIs.

## 6.2 Proposed Folder Structure

```text
backend/
│
├── app/
│   ├── main.py
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── auth.py
│   │       ├── users.py
│   │       ├── workspaces.py
│   │       ├── materials.py
│   │       ├── ai_teacher.py
│   │       ├── assessments.py
│   │       ├── tests.py
│   │       ├── revision.py
│   │       ├── study_plan.py
│   │       └── analytics.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── security.py
│   │   └── permissions.py
│   │
│   ├── services/
│   │   ├── workspace_service.py
│   │   ├── document_service.py
│   │   ├── learning_service.py
│   │   ├── assessment_service.py
│   │   ├── revision_service.py
│   │   └── analytics_service.py
│   │
│   ├── agents/
│   │   ├── orchestrator.py
│   │   ├── document_agent.py
│   │   ├── teaching_agent.py
│   │   ├── assessment_agent.py
│   │   ├── question_agent.py
│   │   ├── evaluation_agent.py
│   │   ├── revision_agent.py
│   │   ├── planner_agent.py
│   │   └── analytics_agent.py
│   │
│   ├── models/
│   ├── schemas/
│   ├── repositories/
│   ├── workers/
│   └── utils/
│
├── tests/
├── requirements.txt
├── Dockerfile
└── README.md
```

## 6.3 Backend Responsibilities

- Verify authentication.
- Enforce workspace permissions.
- Process application requests.
- Manage database transactions.
- Coordinate AI agents.
- Validate AI outputs.
- Store test attempts.
- Update revision records.
- Manage study plans.
- Provide analytics data.
- Handle background tasks.

# 7. Database Architecture

PostgreSQL will be the primary relational database.

pgvector will support semantic retrieval from uploaded educational material.

## 7.1 Main Database Entities

### User Management

**users**
- id
- email
- created_at
- account_status

**user_profiles**
- id
- user_id
- display_name
- preferred_language
- learning_preferences
- age_group (optional)

### Learning Workspaces

**workspaces**
- id
- user_id
- name
- subject
- description
- created_at

**workspace_settings**
- id
- workspace_id
- settings_json

### Learning Materials

**materials**
- id
- workspace_id
- uploaded_by
- title
- file_type
- material_category
- storage_path
- processing_status
- created_at

**document_pages**
- id
- material_id
- page_number
- extracted_text
- extraction_confidence

**topics**
- id
- workspace_id
- title
- parent_topic_id
- source_material_id

**document_chunks**
- id
- material_id
- workspace_id
- page_number
- chunk_text
- embedding

### AI Learning

**conversations**
- id
- user_id
- workspace_id
- created_at

**messages**
- id
- conversation_id
- role
- content
- source_references
- created_at

### Assessments and Tests

**assessments**
- id
- workspace_id
- assessment_type (incl. quarterly)
- scope_type (concept, topic, chapter, multi_chapter, complete_book, quarter)
- configuration
- created_at

**questions**
- id
- assessment_id
- topic_id
- question_text
- question_type (legacy compatible)
- activity_type (extensible registry key)
- payload (format-specific structured JSON)
- evaluation_strategy
- scoring_rules
- marks
- difficulty
- answer_reference

**test_attempts**
- id
- assessment_id
- user_id
- started_at
- completed_at
- option_order (shuffled MCQ order per attempt)
- score
- total_marks

**submitted_answers**
- id
- attempt_id
- question_id
- answer_text
- answer_payload (structured response JSON)
- awarded_marks
- evaluation_feedback

**study_quarters** & **study_quarter_topics**
- configurable chapter-to-quarter groupings per workspace

**vocabulary_items**
- chapter/material-linked terms, meanings, source/target languages, page references

### Revision

**revision_items**
- id
- user_id
- workspace_id
- topic_id
- source_attempt_id
- status
- created_at
- completed_at

**revision_attempts**
- id
- revision_item_id
- score
- feedback
- attempted_at

### Study Planning

**study_plans**
- id
- workspace_id
- user_id
- start_date
- end_date
- status

**study_tasks**
- id
- study_plan_id
- topic_id
- scheduled_date
- completion_status

### Gamification

**achievements**
- id
- name
- description
- points

**user_achievements**
- id
- user_id
- achievement_id
- achieved_at

## 7.2 Data Relationships

- One user can own multiple workspaces.
- One workspace can contain multiple materials.
- One material can contain multiple pages.
- One material can produce multiple document chunks.
- One workspace can contain multiple topics.
- One workspace can have multiple assessments.
- One assessment can contain multiple questions.
- One assessment can have multiple attempts.
- One attempt can contain multiple submitted answers.
- One workspace can have multiple study plans.
- One topic can have multiple revision attempts.

## 7.3 Data Isolation

Every workspace-related operation must validate the authenticated user and workspace ownership.

The backend must never rely only on a frontend-supplied workspace ID.

Database policies, authorization checks, and secure storage rules must prevent unauthorized cross-user access.

Historical assessment records must be retained.

# 8. Document Intelligence Architecture

Document Intelligence is one of the most important systems in SelfriseMind.

## 8.1 Supported Inputs

- PDF documents
- Word documents
- Scanned PDFs
- Images
- Handwritten notes
- Public URLs

## 8.2 Processing Pipeline

```mermaid
flowchart TD
    A[User Uploads Material]
    B[File Validation]
    C[Secure File Storage]
    D[Document Type Detection]
    E{Readable Text Available?}
    F[Text Extraction]
    G[OCR Processing]
    H[Content Cleaning]
    I[Chapter and Topic Detection]
    J[Subject Classification]
    K[Text Chunking]
    L[Embedding Generation]
    M[Store Text and Vectors]
    N[Workspace Ready]

    A --> B --> C --> D --> E
    E -->|Yes| F
    E -->|No| G
    F --> H
    G --> H
    H --> I --> J --> K --> L --> M --> N
```

## 8.3 Processing Requirements

1. Validate file size and format.
2. Store original material securely.
3. Extract text where available.
4. Run OCR when necessary.
5. Preserve page numbers.
6. Detect chapters and topics.
7. Classify the subject.
8. Split content into meaningful chunks.
9. Generate embeddings.
10. Store searchable content.
11. Mark processing status as complete or failed.

Long-running operations should run through background workers.

The user should see processing progress and be able to retry recoverable failures.

## 8.4 Retrieval-Augmented Generation (RAG)

The AI Teacher will use Retrieval-Augmented Generation.

When a learner asks a question:

1. Receive the question and workspace context.
2. Search relevant document chunks.
3. Retrieve matching source passages.
4. Send the selected context to the AI model.
5. Generate a response.
6. Attach source page references where available.
7. Distinguish source-grounded information from general knowledge.

This approach reduces unsupported answers but does not guarantee that AI will never make mistakes. Validation and clear uncertainty handling remain necessary.

# 9. AI Multi-Agent Architecture

## 9.1 Central AI Orchestrator

The Orchestrator will be the central coordination component.

It will:

- Receive learning requests.
- Identify the required task.
- Select the relevant agent.
- Provide the correct workspace context.
- Validate agent outputs.
- Coordinate multi-agent workflows.
- Handle errors and retries.
- Record task status and usage.

## 9.2 Agent Responsibilities

| Agent | Primary Responsibility |
|---|---|
| Document Intelligence | Extract and organize uploaded content |
| Subject Classification | Identify subjects and categories |
| Assessment | Generate diagnostic assessments |
| AI Teaching | Explain and teach concepts |
| Test Pattern | Analyze examination patterns |
| Question Generation | Create questions |
| Evaluation | Mark and explain answers |
| Revision and Recovery | Manage weak-topic practice |
| Study Planner | Generate learning schedules |
| Analytics | Analyze learner progress |
| Voice Interaction | Coordinate voice services |

## 9.3 Agent Workflow Example

A learner uploads a Mathematics book.

1. Document Intelligence extracts its contents.
2. Subject Classification identifies Mathematics.
3. The learner confirms the subject.
4. Document Intelligence identifies chapters and topics.
5. Assessment Agent generates an initial diagnostic test.
6. Evaluation Agent analyzes the results.
7. Study Planner creates a personalized plan.
8. AI Teaching Agent teaches the selected topics.
9. Question Generation Agent creates practice questions.
10. Evaluation Agent marks the responses.
11. Revision Agent adds weak topics to the Revision Center.
12. Analytics Agent updates the learner's performance.

## 9.4 Agent Implementation Strategy

Agents will initially be implemented as modular backend components.

They will communicate through defined internal interfaces and structured inputs and outputs.

Independent microservices will only be introduced when scale, workload, or operational needs justify them.

The system should use model-provider abstraction so AI models can be changed without rewriting core application logic.

# 10. Smart Testing and Evaluation Architecture

## 10.1 Extensible, Subject-Aware Activity Generation

Instead of a fixed list of formats or a single rigid question template, Smart Testing uses a **registry-driven Activity System**:

- **Activity Type Registry:** Defines each format's `activity_type` key, `interaction_model` (`objective_choice`, `text_response`, `blank_fill`, `pair_matching`, `sequence_ordering`, `flashcard_flip`, `label_identification`, `multi_part_rubric`), `evaluation_strategy`, `payload_schema`, and `scoring_rules`. New formats are added by registering a new definition without redesigning core tables or pipelines.
- **Subject-Aware Recommender:** Analyses the workspace subject, extracted chapter/topic content, and uploaded `test_reference` papers to recommend relevant formats with reasons and avoid irrelevant ones. Learners may manually select, deselect, or add any supported format; unsuitable selections trigger a clear warning rather than silent low-quality generation.
- **Flexible Generation Scope & Quantity:** Supports `concept`, `topic`, `chapter`, `multi_chapter`, `complete_book`, and `quarter` scopes. Learners can choose question/card counts or accept AI suggestions, with coverage tracking, anti-repetition checks, and explicit reporting when source content cannot reliably support a requested format/count.

Inputs:

- Workspace & preparation mode (chapter-wise, complete book, or configured quarter)
- Scope (`concept`, `topic`, `chapter`, `multi_chapter`, `complete_book`, `quarter`)
- Material & chapter references
- Activity / question formats (recommended or manually selected)
- Quantity, difficulty, total marks, and duration
- Configurable test pattern reference (`test_patterns`)

Output:

- Structured activity/test set
- Format-specific question/card payloads (`payload`)
- Answer references & scoring rules (`answer_keys` / `scoring_rules`)
- Marks allocation and difficulty metadata

## 10.2 Evaluation

Objective formats (MCQs, True/False, matching pairs, sequence ordering, normalized fill-in-the-blanks) should use deterministic answer checking wherever possible.

Written, reasoning, translation, and open-ended answers use rubric-based AI evaluation with:

- Marking rubrics
- Expected answer points
- Partial-credit rules
- Subject context
- Confidence checks

Flashcard self-ratings are tracked separately from formal assessment scores and do not automatically count as exam mastery.

High-uncertainty evaluations should be flagged rather than presented as unquestionably correct.

## 10.3 Historical Records

Each test attempt must be stored separately.

The latest completed attempt determines current performance, while earlier attempts remain available for history and trend analysis.

# 11. Revision Architecture

The Revision and Recovery system will maintain active and completed revision records.

### Revision Flow

```mermaid
flowchart TD
    A[Test Completed]
    B[Evaluation]
    C{Answer Correct?}
    D[Update Performance]
    E[Create or Update Revision Item]
    F[Practice Weak Topic]
    G[Retest]
    H{Topic Mastered?}
    I[Move to Completed History]
    J[Keep Active for Revision]

    A --> B --> C
    C -->|Yes| D
    C -->|No or Partial| E
    E --> F --> G --> H
    H -->|Yes| I
    H -->|No| J
    J --> F
```

A topic marked as completed can return to the active revision queue when later evidence reveals a weakness.

Revision history must remain available.

# 12. Personalized Study Planner Architecture

The Study Planner will use:

- Learning goals
- Available study time
- Uploaded syllabus
- Workspace topic hierarchy
- Diagnostic results
- Latest performance
- Revision backlog
- Completed activities

The planner should:

1. Break learning goals into tasks.
2. Assign topics to study dates.
3. Recommend suitable revision intervals.
4. Track completion.
5. Recalculate priorities when performance changes.

The learner should be able to modify their study schedule.

# 13. API Architecture

FastAPI will expose versioned REST APIs.

Base path:

`/api/v1`

### Proposed API Endpoints

| Module | Endpoint | Purpose |
|---|---|---|
| Authentication | /auth/me | Current user |
| Workspace | /workspaces | List and create workspaces |
| Workspace | /workspaces/{id} | Workspace details |
| Materials | /materials/upload | Upload document |
| Materials | /materials/{id}/status | Processing status |
| Materials | /materials/{id}/content | Extracted content |
| AI Teacher | /ai/teacher/chat | Teaching conversation |
| Assessment | /assessments/diagnostic | Diagnostic test |
| Tests | /tests/generate | Generate test |
| Tests | /tests/{id}/submit | Submit answers |
| Evaluation | /attempts/{id}/results | Evaluation results |
| Revision | /revision | Active revision list |
| Revision | /revision/{id}/attempts | Revision practice |
| Study Plan | /study-plans | Retrieve study plans |
| Analytics | /analytics/overview | Performance overview |

All protected endpoints must verify authentication and resource ownership.

Large file uploads and long-running AI tasks should use asynchronous workflows where appropriate.

API contracts should be documented through OpenAPI.

# 14. Authentication and Security

## Authentication

Supabase Auth is proposed for:

- User registration
- Login
- Password reset
- Session management
- Token-based authentication

FastAPI must verify authentication tokens before accessing protected resources.

## Authorization

The initial release will focus on individual learner accounts.

Future role-based access may include parent, teacher, and administrator roles.

## Security Requirements

- HTTPS.
- Secure environment variables.
- No private API keys in frontend code.
- File type and size validation.
- Workspace ownership validation.
- Database access policies.
- Secure upload and download permissions.
- API rate limiting.
- Input validation.
- Safe error handling.
- Audit logging for sensitive operations.
- Data retention and deletion policies.

Age-appropriate protections and privacy requirements must be reviewed before launch, particularly for younger learners.

# 15. MCP Architecture

Model Context Protocol will connect compatible AI development tools with selected external services.

MCP is a development and integration mechanism, not a replacement for SelfriseMind's application backend.

## Proposed MCP Integrations

### Figma MCP

Purpose:

- Access design context.
- Inspect components.
- Support design-to-code workflows.
- Assist with UI implementation.

### GitHub MCP

Purpose:

- Repository access.
- Code review.
- Pull request workflows.
- Development collaboration.

### Database MCP

Purpose:

- Assist with database inspection.
- Review schemas.
- Support approved development operations.

Use a development database with restricted permissions. Production data should not be exposed unnecessarily.

### Additional MCP Servers

Only add services when a real project requirement exists.

MCP permissions should follow least-privilege principles.

# 16. Skill.md Architecture

Project-specific skills will provide reusable development instructions.

Proposed structure:

```text
SelfriseMind/
│
├── frontend/
├── backend/
├── docs/
│
├── .agents/
│   └── skills/
│       ├── frontend-design/
│       │   └── skill.md
│       │
│       ├── backend-development/
│       │   └── skill.md
│       │
│       ├── database-architecture/
│       │   └── skill.md
│       │
│       ├── ai-orchestration/
│       │   └── skill.md
│       │
│       ├── document-intelligence/
│       │   └── skill.md
│       │
│       └── testing-and-qa/
│           └── skill.md
│
└── README.md
```

### Skill Responsibilities

**Frontend Design Skill**

Defines UI consistency, design tokens, reusable components, responsive behavior, and accessibility requirements.

**Backend Development Skill**

Defines API structure, service boundaries, validation, authentication, and coding standards.

**Database Architecture Skill**

Defines schema conventions, relationships, migrations, workspace isolation, and data integrity.

**AI Orchestration Skill**

Defines agent interfaces, task routing, model selection, structured outputs, and error handling.

**Document Intelligence Skill**

Defines extraction, OCR, chunking, embeddings, source references, and document-processing validation.

**Testing and QA Skill**

Defines unit testing, integration testing, API testing, security checks, and acceptance criteria.

Skills must contain actionable instructions, not just descriptions.

# 17. Background Processing Architecture

Some operations may take longer than a normal API request.

Examples:

- Large PDF extraction
- OCR
- Embedding generation
- Document indexing
- Full-syllabus test generation
- Analytics aggregation

Redis and Celery are proposed for background job management.

### Background Job Flow

1. Frontend sends an upload request.
2. Backend validates the file.
3. File is saved in secure storage.
4. Backend creates a processing job.
5. Worker retrieves the job.
6. Document is processed.
7. Database records are updated.
8. Frontend retrieves processing status.

Jobs must support retries and clear failure states.

# 18. Deployment Architecture

## Frontend

Recommended initial hosting: Vercel.

## Backend

Containerized FastAPI application hosted on a suitable cloud platform.

## Database and Storage

Managed Supabase PostgreSQL and Storage.

## Background Workers

A separately deployable worker process using the same backend codebase.

## Redis

Managed Redis service for job queues and background task coordination.

### Deployment Environments

**Development**

Local development and testing.

**Staging**

Pre-production testing with separate credentials and test data.

**Production**

Live application for learners.

Each environment must have separate secrets and appropriate access controls.

# 19. Testing Strategy

Testing will be carried out at multiple levels.

### Unit Testing

Test individual backend functions, services, and frontend components.

### Integration Testing

Test API communication, database operations, storage, and AI service integrations.

### Document Testing

Test:

- Normal PDFs
- Scanned PDFs
- Image files
- Handwritten notes
- Multi-chapter documents
- Poor-quality scans

### AI Testing

Evaluate:

- Answer relevance
- Source references
- Hallucination handling
- Question quality
- Evaluation consistency
- Workspace context isolation

### Security Testing

Verify:

- Authentication
- Workspace ownership
- Unauthorized file access
- API permissions
- Input validation
- Secret handling

### User Acceptance Testing

Confirm that learners can successfully complete the entire journey:

Upload → Learn → Test → Evaluate → Revise → Track Progress.

# 20. Development Phases

## Phase 0 – Technical Planning

- Finalize PRD.
- Finalize SAD.
- Create user flows.
- Finalize database schema.
- Define API contracts.
- Define AI agent interfaces.
- Define MCP and skill workflow.

## Phase 1 – UI/UX Design

- Finalize design system.
- Design authentication screens.
- Design dashboard.
- Design workspaces.
- Design material upload.
- Design AI Teacher.
- Design tests and revision.
- Design analytics.
- Review mobile responsiveness.

## Phase 2 – Project Setup

- Create GitHub repository.
- Initialize frontend.
- Initialize backend.
- Configure environment variables.
- Configure database.
- Set up MCP integrations.
- Create project skill files.
- Configure development workflow.

## Phase 3 – Core Platform

- Authentication.
- User profile.
- Dashboard.
- Workspace creation.
- Workspace isolation.

## Phase 4 – Document Intelligence

- File upload.
- Secure storage.
- PDF processing.
- OCR.
- Text extraction.
- Subject identification.
- Chapter detection.
- Semantic indexing.

## Phase 5 – AI Teacher

- AI service integration.
- Orchestrator.
- RAG retrieval.
- Source citations.
- Text-based teaching.
- Conversation history.

## Phase 6 – Assessment and Testing

- Diagnostic assessment.
- Question generation.
- Test configuration.
- Answer submission.
- Evaluation.
- Result history.

## Phase 7 – Revision and Study Planning

- Weakness detection.
- Revision queue.
- Retesting.
- Completion history.
- Personalized study plans.

## Phase 8 – Analytics and Voice

- Performance dashboard.
- Historical trends.
- Study progress.
- Voice interaction.
- Gamification.

## Phase 9 – Quality Assurance and Launch

- End-to-end testing.
- Security review.
- Performance optimization.
- Deployment.
- Production monitoring.

# 21. Key Technical Decisions

| Decision | Selected Approach |
|---|---|
| Frontend | Next.js + React + TypeScript |
| Backend | FastAPI + Python |
| Database | PostgreSQL |
| Semantic Search | pgvector |
| Authentication | Supabase Auth |
| Storage | Supabase Storage |
| AI Architecture | Modular multi-agent orchestration |
| Document Processing | Python + OCR |
| Background Jobs | Redis + Celery |
| API | REST + OpenAPI |
| UI/UX | Figma |
| Version Control | GitHub |
| Development Assistance | MCP + skill.md |
| Hosting | Vercel + container-based backend hosting |

These are proposed decisions for the first implementation and should be validated against actual deployment cost, provider availability, and testing results before production launch.

# 22. Final Architecture Statement

SelfriseMind will use a modular, API-driven architecture with a separate frontend and backend, managed relational data storage, secure document storage, and a centralized AI orchestration layer.

The architecture will support multiple learning workspaces, source-grounded AI teaching, intelligent assessment, personalized revision, and performance tracking.

The system will initially prioritize a maintainable MVP and evolve into a scalable AI-powered learning ecosystem as usage and product requirements grow.

**SelfriseMind**

**Rise Into Your Potential.**