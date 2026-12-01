# SelfriseMind
## Product Requirements Document (PRD)

**Product Name:** SelfriseMind  
**Tagline:** Rise Into Your Potential.  
**Product Type:** AI-Powered Personalized Learning & Examination Platform  
**Initial Market:** Pakistan  
**Target Audience:** Learners of all age groups  
**Document Status:** Initial Product Requirements – Version 1.0

---

# 1. Product Overview

SelfriseMind is an AI-powered personalized learning and examination platform designed to help individuals learn any subject through their own study materials and AI-powered teaching.

The platform will work as a personal AI teacher, learning assistant, examiner, revision coach, and performance analyst.

Unlike traditional learning platforms that follow predefined courses and curricula, SelfriseMind allows learners to upload their own books, notes, syllabi, past papers, and test patterns.

The AI system analyzes the uploaded content, identifies subjects and topics, evaluates the learner's existing knowledge, and creates a personalized learning experience.

Learners can study through text and voice, ask questions from their books, practice questions, take examinations, review mistakes, and track their progress over time.

**Core Philosophy:**

SelfriseMind is not just a platform for studying. It is a platform for continuous learning, self-improvement, and personal growth.

# 2. Vision and Mission

## Vision

To make personalized, intelligent, and accessible learning available to everyone.

## Mission

To help learners understand their potential, overcome learning difficulties, develop knowledge, and achieve their educational goals through AI-powered personalized learning.

# 3. Target Audience

The platform will initially target users in Pakistan while supporting learners across different age groups and educational levels.

### Primary Users

- School students
- College and university students
- Independent learners
- Professional learners
- Individuals preparing for examinations
- People learning new subjects and skills

### Subject Coverage

The platform will not be restricted to a fixed list of subjects or educational boards.

Examples of featured subjects:

- Mathematics
- English
- Urdu
- Arabic
- Science
- Computer Science
- Biology
- Physics
- Chemistry
- History
- Business Studies

The AI must dynamically identify additional subjects from uploaded learning materials.

# 4. Product Goals

1. Provide an AI-powered personal teacher for every learner.
2. Support learning through user-uploaded books and materials.
3. Create personalized study plans based on individual performance.
4. Evaluate knowledge through intelligent assessments and examinations.
5. Identify weaknesses and provide continuous improvement.
6. Make learning accessible through text and voice.
7. Track learning progress through meaningful analytics.
8. Encourage consistent learning through revision and gamification.

# 5. Core Product Features

## 5.1 AI Teacher

The AI Teacher will act as a personal tutor.

### Functional Requirements

- Explain concepts in simple language.
- Answer questions from uploaded books.
- Explain difficult topics step by step.
- Provide examples and practical applications.
- Support text-based conversations.
- Support voice-based conversations.
- Explain content in English, Urdu, and Roman Urdu / Roman English.
- Support Arabic and other languages where feasible, with proper RTL rendering for Urdu and Arabic.
- Allow learners to change their preferred response language at any time during a conversation.
- Explain difficult concepts in the language the learner understands best.
- Allow learners to ask follow-up questions.
- Repeat explanations when a learner does not understand.
- Adapt explanations to the learner's level.

### Special Learning Actions

- Ask Your Book
- Explain This Page
- Teach Me Again
- Explain With Examples
- Simplify This Topic
- Test My Understanding

The AI must distinguish between answers grounded in uploaded materials and answers based on its general knowledge.

When the uploaded source does not contain sufficient information, the AI must communicate this clearly instead of inventing an answer.

## 5.2 Learning Material Upload System

Learners can upload their own educational materials.

### Supported Formats

- PDF books
- PDF syllabi
- Word documents
- Images and scanned pages
- Handwritten notes (where OCR can reliably interpret them)
- Past papers
- Sample papers
- Test-pattern images
- Public educational URLs and links

### Upload Categories

**A. Learning Material**
- Books
- Syllabus
- Class notes
- Chapters
- Study guides
- Educational documents

**B. Test Reference**
- Past papers
- Sample papers
- Examination patterns
- Question paper images
- Marking schemes

### Document Intelligence

The system must:

1. Extract readable text from documents.
2. Perform OCR on scanned pages and images.
3. Identify chapters, headings, topics, and concepts.
4. Organize material into a structured learning hierarchy.
5. Identify the subject and suggest a category.
6. Ask the learner to confirm the subject if classification is uncertain.
7. Preserve document and page references.
8. Make uploaded content searchable by the AI Teacher.

### Independent Learning Workspaces

Learners must be able to create separate workspaces for different books, courses, or subjects.

Examples:

- Mathematics – My Class Notes
- English – Grammar Book
- Arabic – Sarf and Nahw
- Biology – Chapter Preparation

Each workspace must maintain its own:

- Uploaded materials
- Chapters and topics
- AI Teacher context
- Learning progress
- Personalized study plan
- Tests and examination history
- Revision queue
- Performance analytics

The system must prevent information from one workspace from accidentally mixing with another.

### Book & Chapter Hub and Preparation Modes

After a book is uploaded and chapters are identified, opening that book must display a separate chapter list. Each chapter must provide its own:

- Reading and learning view
- Chapter-scoped AI Tutor assistance
- Vocabulary and word meanings
- Practice questions and activities
- Chapter-specific tests
- Chapter performance, progress, and revision history

Learners must have three preparation modes:

**A. Chapter-wise Preparation:** Study and test each chapter separately, track per-chapter completion and performance, and revisit any chapter.

**B. Complete Book Preparation:** Study or revise all chapters together, generate mixed questions from the entire book, conduct complete-book tests, and identify weak chapters and concepts.

**C. Quarterly Preparation:** Allow learners (or teachers in future phases) to group selected chapters into configurable quarters (never hardcoded), prepare and revise each quarter separately, and run combined quarterly assessments.

## 5.3 Personalized Study Plan

The system will create an individual learning plan based on the learner's goals, available material, assessment results, and performance.

### Inputs

- Selected workspace
- Uploaded syllabus and books
- Initial assessment results
- Learning goals
- Available study time
- Preferred study schedule
- Current strengths and weaknesses

### Functional Requirements

- Generate daily study plans.
- Generate weekly study plans.
- Divide large subjects into manageable topics.
- Recommend the next topic to study.
- Schedule practice and revision.
- Adjust the study plan based on test performance.
- Identify incomplete topics.
- Track planned versus completed learning activities.

The study plan must remain dynamic rather than becoming a fixed schedule.

## 5.4 Initial AI Assessment

Before creating a personalized learning journey, the system should offer an initial knowledge assessment.

### Assessment Process

1. Identify the selected subject and workspace.
2. Analyze the available learning material.
3. Generate an appropriate diagnostic assessment.
4. Evaluate the learner's answers.
5. Identify strong and weak areas.
6. Estimate the learner's current knowledge level.
7. Recommend a personalized study plan.

The diagnostic assessment should not assume that every learner has the same knowledge level.

## 5.5 Smart Testing System

The platform will generate tests using uploaded learning material and selected test references.

### Test & Activity Configuration

Learners should be able to select:

- Workspace or book
- Generation scope: individual concept/question, selected topic, entire chapter, multiple selected chapters, complete book, or configured quarter
- Activity / question format(s) (learners may accept AI recommendations or manually select/deselect/add any supported format; the system warns clearly if a chosen format is unsuitable or unsupported by the available content and never silently generates irrelevant activities)
- Quantity (learner-chosen number of questions/cards or AI-suggested quantity, ensuring meaningful content coverage, minimal repetition, and reporting if content cannot produce reliable items)
- Difficulty level
- Total marks and test duration (for timed/marked tests)
- Test pattern reference (configurable, e.g., `25 MCQs = 25 marks, 15 Short = 45 marks, 3 Long = 30 marks, Total = 100 marks`, never hardcoded across subjects or institutions)

Learners can return to the same chapter, topic, or book later to generate additional activities in different formats without overwriting earlier work.

### Extensible, Subject-Aware Activity Formats

Instead of a fixed list, the platform must support an extensible activity-generation system that analyses uploaded books, chapters, subjects, and test references to recommend relevant formats and avoid irrelevant ones:

- **Core formats:** MCQs (with shuffled options), Short Questions, Long Written Answers, True or False, Fill in the Blanks, Practical Questions
- **Language & vocabulary formats:** Vocabulary and word meanings, Arabic-to-Urdu / Urdu-to-Arabic recall, Flashcards (vocabulary, meanings, Q&A pairs), Translation exercises, Grammar exercises
- **Subject-specific & analytical formats (extensible):** Matching columns/pairs, Give reasons / Explain why, Numericals and formula-based problems, Definitions and differences, Diagram-based labeling/identification, Sequence and ordering, Case-based and application-based questions
- **Future formats:** Voice-based Q&A practice (Phase 2) and additional subject-specific formats added without redesigning the application

### Difficulty Levels

- Easy
- Medium
- Hard

### Testing Modes

**Practice Test:** Practice a selected topic.

**Surprise Test:** Generate a test without revealing the exact questions beforehand.

**Exam Simulation:** Simulate an examination using a selected test pattern, marks, and duration.

**Chapter Test:** Test knowledge of an individual chapter.

**Full Syllabus Test:** Evaluate multiple chapters or the complete uploaded syllabus.

### Test Pattern Intelligence

The system must support two methods:

1. User-uploaded past papers, sample papers, and test-pattern documents.
2. Optional retrieval of publicly available examination patterns from the internet when requested.

Internet-retrieved information must include its source and retrieval date. Prefer reliable official or trusted educational sources.

If a source is inaccessible or requires private access, the learner must be asked to upload the relevant document.

## 5.6 AI Assessment and Evaluation System

The Evaluation Agent will assess learner responses.

### Functional Requirements

- Evaluate MCQs automatically.
- Evaluate short and long answers using suitable rubrics.
- Identify correct, incorrect, and partially correct answers.
- Provide marks and explanations.
- Explain why an answer is incorrect.
- Suggest the correct answer.
- Identify the underlying weak concept.
- Map mistakes to relevant chapters or source pages where possible.

Subject-specific marking rules and teacher-configurable rubrics should be supported where needed.

The AI must communicate uncertainty when an answer cannot be reliably evaluated.

- Use deterministic evaluation wherever possible (e.g., MCQs, True/False, matching pairs, sequence ordering, normalized fill-in-the-blanks).
- Use rubric-based AI evaluation for written, reasoning, and open-ended answers with partial marks and actionable feedback.
- Keep flashcard self-ratings separate from formal assessment scores; flashcard self-ratings must not automatically count as exam mastery.

## 5.7 Revision Center

The Revision Center is a core feature of SelfriseMind, supporting the continuous learning loop: **Learn → Practice → Evaluate → Revise → Practice Again**.

Its purpose is to help learners overcome weaknesses through repeated learning and practice.

### Automatic Revision Queue

The system must automatically add:

- Incorrect answers
- Partially correct answers
- Weak vocabulary and word meanings
- Weak topics and chapters
- Concepts requiring further practice

### Revision Actions

Learners can:

- Review previous mistakes.
- Read explanations.
- Ask the AI Teacher for clarification.
- Practice new questions on the same topic.
- Retake topic-based tests.
- Repeat revision as many times as needed, subject to applicable usage limits.
- Manually mark a topic as "Done" or "I'm Confident."

### Revision Status

Each revision item should have a status:

- New
- Needs Practice
- In Progress
- Completed

Completed items must move into revision history rather than being permanently deleted.

If a future test reveals the same weakness again, the topic must automatically return to the active revision queue.

## 5.8 Performance Analytics

The analytics system will provide a clear picture of the learner's progress.

### Dashboard Metrics

- Overall learning progress
- Subject-wise performance
- Chapter-wise performance
- Latest test score
- Historical test results
- Study time
- Completed topics
- Pending topics
- Current weak areas
- Revision progress
- Learning consistency

### Historical Performance

The platform must preserve all previous assessment and test attempts.

The latest attempt should determine the learner's current performance status, while historical attempts remain available for comparison.

### Analytics Visualizations

- Score progression charts
- Subject performance charts
- Topic mastery indicators
- Study activity trends
- Revision completion progress
- Test history

The system must not overwrite or delete historical results when a learner retakes a test.

## 5.9 Voice-Based Learning

Voice interaction will make the platform more accessible and interactive.

### Functional Requirements

- Speech-to-text input.
- Text-to-speech output.
- Voice-based AI Teacher.
- Spoken explanations.
- Multilingual voice interaction where supported.
- Ability to switch between text and voice.
- Pronunciation and speaking practice where relevant.

Voice functionality should work as an additional learning method, not a replacement for text-based learning. Because reliable free ($0) multilingual STT/TTS (especially for Urdu/Arabic) is not feasible within MVP single-service hosting constraints without paid speech APIs, voice interaction and voice-based Q&A practice are scheduled for Product Phase 2.

## 5.10 Gamification

Gamification will encourage consistency without distracting learners from educational goals.

### Features

- Learning points
- Achievement badges
- Daily learning streaks
- Weekly challenges
- Revision achievements
- Learning milestones
- Progress rewards

Rewards should recognize meaningful learning activities, not simply time spent on the platform.

## 5.11 Parent Dashboard – Future Module

The initial product will prioritize individual learner accounts.

A Parent Dashboard may be introduced in a later release.

Potential capabilities:

- View learning progress.
- Review completed assessments.
- Monitor study consistency.
- View strengths and weaknesses.
- Receive progress reports.

This module is not a mandatory MVP requirement.

# 6. Website Information Architecture

The initial application navigation should include:

1. Dashboard
2. My Learning Materials
3. Explore Subjects
4. AI Teacher
5. Smart Tests
6. My Revision Center
7. Personalized Study Plan
8. Performance Analytics
9. Settings and Profile

### Dashboard

The dashboard should provide a quick overview of:

- Current learning workspaces
- Today's study plan
- Continue Learning
- Upcoming revision activities
- Recent test results
- Current learning progress

### My Learning Materials

- Upload new materials.
- View uploaded books.
- Manage learning workspaces.
- Organize chapters and topics.
- Manage test references.
- Search uploaded documents.

### Explore Subjects

Display featured subjects while allowing dynamically detected subjects to be added.

Subject discovery must not be restricted to a predefined list.

# 7. Core User Journey

## New Learner Journey

1. User visits SelfriseMind.
2. Creates an individual account.
3. Completes basic profile information.
4. Creates a learning workspace.
5. Uploads a book, syllabus, or study material.
6. AI processes the document.
7. AI identifies the subject, chapters, and topics.
8. User confirms the detected subject if required.
9. User takes an initial assessment.
10. AI identifies strengths and weaknesses.
11. AI generates a personalized study plan.
12. User starts learning with the AI Teacher.
13. User completes topic-based practice and tests.
14. AI evaluates responses.
15. Weak topics enter the Revision Center.
16. Analytics update based on the latest results.
17. The study plan adapts to the learner's progress.

## Returning Learner Journey

1. User logs in.
2. Opens an existing workspace.
3. Reviews the dashboard.
4. Continues the next recommended lesson.
5. Completes assigned learning activities.
6. Practices weak topics.
7. Takes a new test.
8. Reviews the updated performance analytics.

# 8. AI Multi-Agent Architecture

SelfriseMind will use an AI orchestration architecture to coordinate specialized learning tasks.

A Central AI Orchestrator will manage task routing, context, agent communication, and workflow execution.

### Proposed Logical Agents

**1. Central AI Orchestrator**
- Receives user requests.
- Determines which agent should handle each task.
- Coordinates multi-step workflows.
- Maintains workspace-specific context.
- Manages errors and fallback behavior.

**2. Document Intelligence Agent**
- Processes PDFs, images, and documents.
- Extracts educational content.
- Performs OCR.
- Identifies chapters and concepts.

**3. Subject Classification Agent**
- Identifies subjects.
- Organizes learning material.
- Detects uncertain classifications.

**4. Assessment Agent**
- Generates initial diagnostic assessments.
- Identifies existing knowledge levels.

**5. AI Teaching Agent**
- Explains concepts.
- Answers questions.
- Provides examples and step-by-step teaching.

**6. Test Pattern Agent**
- Analyzes past papers and sample papers.
- Identifies question structures and examination patterns.

**7. Question Generation Agent**
- Generates questions based on learning material and selected patterns.
- Supports different difficulty levels and question types.

**8. Evaluation Agent**
- Evaluates learner responses.
- Assigns marks.
- Identifies mistakes and weak concepts.

**9. Learning Analytics Agent**
- Analyzes performance.
- Tracks progress.
- Identifies learning trends.

**10. Study Planner Agent**
- Creates personalized study schedules.
- Adjusts plans based on learner performance.

**11. Voice Interaction Agent**
- Coordinates speech recognition and voice responses.

**12. Revision and Recovery Agent**
- Manages revision queues.
- Recommends targeted practice.
- Tracks topic recovery and mastery.

These agents represent logical responsibilities. They do not necessarily require separate AI models or independent servers. Models and services should be reused where appropriate to manage cost, complexity, and performance.

# 9. Technical Architecture

The frontend and backend must be developed separately.

## 9.1 Frontend

The frontend will handle:

- User interface
- Authentication screens
- Dashboard
- Learning workspaces
- Material upload interface
- AI Teacher interface
- Smart Testing interface
- Revision Center
- Analytics visualizations
- Voice interaction controls
- Responsive layouts

The frontend must communicate with backend services through secure APIs.

## 9.2 Backend

The backend will handle:

- Authentication and authorization
- User and workspace management
- File upload and storage
- Document processing
- OCR and text extraction
- AI orchestration
- Agent workflows
- AI conversations
- Question generation
- Test evaluation
- Revision queue management
- Personalized study planning
- Analytics calculations
- Voice service integration
- Database operations

The backend must remain independent of frontend implementation so that APIs and services can be maintained or expanded without rebuilding the entire application.

## 9.3 Database and Storage

The system should maintain structured data for:

- Users
- Profiles
- Learning workspaces
- Uploaded materials
- Extracted document content
- Chapters and topics
- AI conversations
- Diagnostic assessments
- Tests and questions
- Test attempts
- Evaluation results
- Revision items
- Study plans
- Learning activity
- Analytics records
- Achievements

Uploaded documents should be stored securely, with database records referencing the relevant files and workspace.

## 9.4 API Design

The backend should expose documented APIs for frontend communication.

APIs should support:

- Authentication
- Workspace management
- File upload
- Document processing status
- AI teaching requests
- Assessment generation
- Test submission
- Evaluation
- Revision management
- Study plan retrieval
- Analytics retrieval

API validation, authorization, error handling, and rate limiting must be implemented.

# 10. MCP and Skill-Based Development Workflow

MCP and project-specific skill files will be part of the AI-assisted development workflow.

## Model Context Protocol (MCP)

MCP will allow compatible AI development tools to interact with external services and project resources.

Potential integrations:

- Figma MCP for design workflows.
- GitHub MCP for repository workflows.
- Database MCP for supported database operations.
- Development tools MCP for project assistance and debugging.

Only required and trusted MCP servers should be connected, with appropriate permissions.

## Skill.md

Project-specific skill files will define reusable instructions for AI development agents.

Proposed skills:

- `frontend-design/skill.md`
- `backend-development/skill.md`
- `database-architecture/skill.md`
- `ai-orchestration/skill.md`
- `document-intelligence/skill.md`
- `testing-and-qa/skill.md`

Each skill should explain its responsibilities, coding standards, expected outputs, constraints, and validation steps.

The AI coding workflow should read the relevant skill before carrying out a specialized development task.

MCP provides tool connectivity; skill files provide reusable task instructions. They serve different purposes and should work together.

# 11. Non-Functional Requirements

## Performance

- Responsive user interface.
- Efficient document processing.
- Background processing for large files.
- Clear processing status and error feedback.
- Optimized AI request handling.

## Security

- Secure authentication.
- Role and workspace-level access control.
- Secure file storage.
- Protected API endpoints.
- Input validation.
- Protection against unauthorized document access.
- Appropriate data encryption.
- Secure handling of API keys and secrets.

## Privacy and Safety

- Protect learner information and uploaded materials.
- Apply age-appropriate experiences and safeguards.
- Avoid exposing one user's data to another user.
- Provide suitable data retention and deletion controls.
- Respect copyright and support only user-owned or authorized content.
- Do not provide unauthorized redistribution of copyrighted books.

## Scalability

The architecture should support future expansion in:

- Number of learners
- Uploaded documents
- Learning workspaces
- AI requests
- Subjects and languages
- Agent workflows
- New learning modules

## Reliability

- Preserve test and learning history.
- Handle failed document-processing tasks.
- Prevent duplicate revision records where inappropriate.
- Maintain data consistency.
- Provide recoverable error states.

# 12. MVP Scope

The first release should prioritize a working end-to-end learning experience rather than building every advanced feature at once.

### MVP – Essential Features

1. Individual user authentication.
2. Learning workspace creation.
3. Learning material upload.
4. Document extraction and OCR.
5. Subject and topic identification.
6. AI Teacher with source-grounded answers.
7. Initial diagnostic assessment.
8. Basic personalized study plan.
9. Smart activity and test generation (subject-aware extensible formats, chapter/book/quarterly preparation, configurable test patterns).
10. Automated evaluation (deterministic + rubric-based AI) with explanations.
11. Revision Center (`Learn → Practice → Evaluate → Revise → Practice Again`, including weak vocabulary).
12. Test history and basic performance analytics.
13. Basic text-based AI interaction.

### Phase 2 – Advanced Learning

1. Voice-based AI Teacher.
2. Advanced test-pattern analysis.
3. Exam Simulation.
4. Surprise Tests.
5. Advanced analytics.
6. Dynamic study-plan adjustments.
7. Gamification.
8. Expanded multilingual support.

### Phase 3 – Expansion

1. Parent Dashboard.
2. Advanced speaking and pronunciation practice.
3. Additional AI learning agents.
4. More external educational integrations.
5. Advanced learning recommendations.
6. Wider market and language expansion.

# 13. Success Metrics

Product success should be measured through meaningful learning outcomes.

### User Engagement

- Active learners
- Returning learners
- Learning sessions per week
- Workspace creation rate
- Material upload completion rate

### Learning Performance

- Diagnostic-to-latest-test improvement
- Topic mastery improvement
- Revision completion rate
- Reduction in repeated mistakes
- Study-plan completion rate

### Product Quality

- Document extraction accuracy
- AI answer relevance
- Evaluation consistency
- Test generation quality
- System availability
- AI response latency

Metrics should be measured over time and segmented by subject, workspace, and learner level where appropriate.

# 14. Key Risks and Mitigation

**Risk: Incorrect document extraction**

Mitigation: OCR confidence checks, page previews, editable extracted text, and user correction.

**Risk: AI hallucinations**

Mitigation: Source-grounded retrieval, page references, clear separation of general knowledge, and uncertainty handling.

**Risk: Inaccurate answer evaluation**

Mitigation: Subject-specific rubrics, answer references, confidence checks, and manual review options where necessary.

**Risk: Mixing different workspaces**

Mitigation: Strict workspace-level context isolation and access control.

**Risk: Expensive AI operations**

Mitigation: Model selection based on task complexity, caching, asynchronous processing, and reusable services.

**Risk: Unreliable external test patterns**

Mitigation: Source validation, retrieval dates, and user-uploaded references as the primary source.

# 15. Out of Scope for Initial MVP

The following are not mandatory for the first release:

- Fixed curriculum or board-specific course libraries.
- Live classroom teaching.
- Public social learning communities.
- Parent accounts and monitoring.
- Paid tutoring marketplaces.
- Unrestricted distribution of copyrighted educational books.
- Fully autonomous high-stakes examination decisions.

# 16. Final Product Definition

SelfriseMind will be an AI-powered personalized learning ecosystem where every learner can bring their own educational material, learn with an intelligent AI Teacher, assess their knowledge, identify weaknesses, revise difficult concepts, and continuously track their growth.

The platform will combine document intelligence, AI teaching, smart assessment, personalized planning, revision management, and learning analytics through a modular and scalable architecture.

**SelfriseMind**

**Rise Into Your Potential.**