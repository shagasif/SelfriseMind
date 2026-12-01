export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: Record<string, unknown>;
  request_id?: string;
}

export interface ApiErrorResponse {
  error: ApiErrorDetail;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface AuthProfileSummary {
  display_name: string;
  preferred_language: string;
}

export interface AuthMeResponse {
  id: string;
  email: string;
  role: string;
  account_status: string;
  onboarding_completed: boolean;
  consents_required: string[];
  profile: AuthProfileSummary | null;
}

export type ConsentType = "terms" | "privacy" | "guardian_consent" | "marketing";

export interface ConsentItem {
  type: ConsentType;
  document_version: string;
  granted: boolean;
}

export type AgeGroup = "under_13" | "13_17" | "18_24" | "25_plus";
export type EducationLevel =
  | "primary"
  | "matric"
  | "intermediate"
  | "o_level"
  | "a_level"
  | "undergraduate"
  | "professional"
  | "other";
export type SupportedLanguage = "en" | "ur" | "roman_ur" | "ar";

export interface ProfileResponse {
  user_id: string;
  display_name: string;
  age_group: AgeGroup | null;
  education_level: EducationLevel | null;
  preferred_language: SupportedLanguage;
  ui_language: string;
  timezone: string;
  learning_preferences: Record<string, unknown>;
  onboarding_completed_at: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface ProfileUpdateRequest {
  display_name?: string;
  age_group?: AgeGroup | null;
  education_level?: EducationLevel | null;
  preferred_language?: SupportedLanguage;
  timezone?: string;
  learning_preferences?: Record<string, unknown>;
  complete_onboarding?: boolean;
}

export interface SubjectItem {
  id: string;
  name: string;
  slug: string;
  is_featured: boolean;
  origin: string;
  created_at: string;
}

export interface SubjectListResponse {
  items: SubjectItem[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface WorkspaceSubjectSummary {
  id: string;
  name: string;
  slug: string;
}

export interface WorkspaceCounts {
  materials: number;
  topics: number;
  open_revision_items: number;
  tests_taken: number;
}

export interface WorkspaceReadiness {
  materials_ready: boolean;
  diagnostic_done: boolean;
  active_plan: boolean;
}

export interface WorkspaceResponse {
  id: string;
  name: string;
  description: string | null;
  subject: WorkspaceSubjectSummary | null;
  subject_status: string;
  subject_confidence: string | null;
  learning_goal: string | null;
  target_date: string | null;
  status: "active" | "archived";
  last_activity_at: string | null;
  created_at: string;
  updated_at: string | null;
  counts: WorkspaceCounts;
  readiness: WorkspaceReadiness;
}

export interface WorkspaceListResponse {
  items: WorkspaceResponse[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface WorkspaceCreateRequest {
  name: string;
  description?: string | null;
  subject_id?: string | null;
  learning_goal?: string | null;
  target_date?: string | null;
}

export interface WorkspaceUpdateRequest {
  name?: string;
  description?: string | null;
  learning_goal?: string | null;
  target_date?: string | null;
  status?: "active" | "archived";
}

export type AnswerMode = "source_only" | "mixed_labeled";
export type LearnerLevel = "beginner" | "intermediate" | "advanced";

export interface WorkspaceSettingsResponse {
  workspace_id: string;
  answer_mode: AnswerMode;
  explanation_language: SupportedLanguage | null;
  learner_level: LearnerLevel | null;
  daily_study_minutes: number | null;
  study_days: number[];
  settings: Record<string, unknown>;
  updated_at: string | null;
}

export interface WorkspaceSettingsUpdateRequest {
  answer_mode?: AnswerMode;
  explanation_language?: SupportedLanguage | null;
  learner_level?: LearnerLevel | null;
  daily_study_minutes?: number | null;
  study_days?: number[];
  settings?: Record<string, unknown>;
}

export type MaterialCategory = "learning" | "test_reference";
export type MaterialType =
  | "book"
  | "syllabus"
  | "class_notes"
  | "chapter"
  | "study_guide"
  | "document"
  | "past_paper"
  | "sample_paper"
  | "exam_pattern"
  | "marking_scheme"
  | "other";
export type TopicType = "unit" | "chapter" | "topic" | "subtopic" | "concept";

export interface JobSummary {
  id: string;
  job_type: string;
  status: string;
  current_step: string | null;
  progress_pct: number;
  last_completed_page?: number;
  attempt_count: number;
  max_attempts: number;
  error_code: string | null;
  error_message: string | null;
  subject_type: string | null;
  subject_id: string | null;
  result: Record<string, unknown> | null;
  queued_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface MaterialResponse {
  id: string;
  workspace_id: string;
  title: string;
  material_category: MaterialCategory;
  material_type: MaterialType;
  source_type: string;
  original_filename: string | null;
  mime_type: string | null;
  file_size_bytes: number | null;
  page_count: number | null;
  processing_status:
    | "awaiting_upload"
    | "queued"
    | "processing"
    | "needs_review"
    | "ready"
    | "failed";
  processing_error: string | null;
  copyright_attested_at: string | null;
  created_at: string;
  updated_at: string | null;
}

export interface MaterialUploadResponse {
  material: MaterialResponse;
  job: JobSummary;
}

export interface MaterialListResponse {
  items: MaterialResponse[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface MaterialUpdateRequest {
  title?: string;
  material_category?: MaterialCategory;
  material_type?: MaterialType;
}

export interface MaterialStatusResponse {
  material_id: string;
  processing_status: string;
  processing_error: string | null;
  page_count: number | null;
  pages_needs_review: number;
  topics_detected: number;
  job: JobSummary | null;
}

export interface DocumentPageResponse {
  page_number: number;
  extraction_method: string;
  text: string;
  extracted_text: string;
  corrected_text: string | null;
  is_corrected: boolean;
  extraction_confidence: string | null;
  needs_review: boolean;
  page_status?: string;
}

export interface UploadSessionResponse {
  id: string;
  workspace_id: string;
  material_id: string | null;
  title: string;
  material_category: string;
  material_type: string;
  original_filename: string;
  total_size_bytes: number;
  chunk_size_bytes: number;
  total_chunks: number;
  received_chunks: number[];
  status: string;
  expires_at: string;
  created_at: string;
}

export interface UploadChunkResponse {
  session_id: string;
  chunk_index: number;
  received_chunks: number[];
  total_chunks: number;
}

export type LearningAction =
  | "ask_book"
  | "explain_page"
  | "teach_again"
  | "explain_examples"
  | "simplify"
  | "test_understanding"
  | "free_chat";

export type TeacherLanguage = "en" | "ur" | "roman_ur" | "ar";

export type GroundingStatus =
  | "grounded"
  | "partially_grounded"
  | "general_knowledge"
  | "insufficient_source";

export interface ConversationResponse {
  id: string;
  workspace_id: string;
  title: string | null;
  mode: string;
  topic_id: string | null;
  revision_item_id: string | null;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface ConversationListResponse {
  items: ConversationResponse[];
}

export interface CitationResponse {
  chunk_id: string | null;
  material_id: string;
  material_title: string | null;
  page_number: number | null;
  quote_snippet?: string | null;
  snippet?: string | null;
  relevance_score?: string | null;
  is_verified?: boolean;
}

export interface MessageResponse {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system_note";
  content: string;
  learning_action: LearningAction | null;
  input_mode: string;
  language: TeacherLanguage | null;
  grounding_status: GroundingStatus | null;
  feedback_rating: number | null;
  feedback_comment: string | null;
  citations: CitationResponse[];
  created_at: string;
  general_knowledge_note?: string | null;
}

export interface ConversationDetailResponse {
  conversation: ConversationResponse;
  messages: MessageResponse[];
}

export interface DocumentPageListResponse {
  items: DocumentPageResponse[];
  total_pages: number;
}

export interface TopicSourceSummary {
  material_id: string;
  start_page: number | null;
  end_page: number | null;
}

export interface TopicNodeResponse {
  id: string;
  title: string;
  topic_type: TopicType;
  description: string | null;
  order_index: number;
  depth: number;
  origin: string;
  is_confirmed: boolean;
  sources: TopicSourceSummary[];
  children: TopicNodeResponse[];
}

export interface TopicTreeResponse {
  items: TopicNodeResponse[];
}

export interface TopicCreateRequest {
  title: string;
  topic_type?: TopicType;
  parent_topic_id?: string | null;
  description?: string | null;
  order_index?: number;
}

export interface TopicUpdateRequest {
  title?: string;
  topic_type?: TopicType;
  parent_topic_id?: string | null;
  description?: string | null;
  order_index?: number;
}

export interface SearchResultItem {
  chunk_id: string;
  material_id: string;
  material_title: string;
  page_start: number;
  page_end: number;
  heading_path: string | null;
  snippet: string;
  score: number;
}

export interface SearchResponse {
  items: SearchResultItem[];
}
