export type UserRole = 'student' | 'admin';

export interface User {
  id: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  student_profile?: StudentProfileSummary | null;
}

export interface StudentProfileSummary {
  id: string;
  name: string;
  registration_number: string;
  program: string;
  branch: string;
  batch: number;
  cgpa: number;
  github_username: string | null;
  leetcode_username?: string | null;
  composite_score: number;
  is_verified: boolean;
}

export type PlatformType = 'github' | 'leetcode' | 'codeforces' | 'codechef';
export type SyncStatus = 'synced' | 'syncing' | 'failed' | 'pending';
export type MetricValue = string | number | boolean | null | undefined;

export interface ConnectedAccount {
  id: string;
  student_id: string;
  platform: PlatformType;
  username: string;
  display_name: string | null;
  avatar_url: string | null;
  profile_url: string;
  is_verified: boolean;
  metrics: Record<string, MetricValue>;
  score: number;
  sync_status: SyncStatus;
  last_synced_at: string | null;
  sync_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface GitHubRepoSummary {
  id: number;
  name: string;
  full_name: string;
  html_url: string;
  description: string | null;
  homepage: string | null;
  language: string | null;
  topics: string[];
  stargazers_count: number;
  forks_count: number;
  private: boolean;
  fork: boolean;
  default_branch: string;
  updated_at: string | null;
}

export interface GitHubReposResponse {
  connected: boolean;
  username: string | null;
  repos: GitHubRepoSummary[];
}

export interface StudentProfile {
  id: string;
  user_id: string;
  name: string;
  registration_number: string;
  program: string;
  branch: string;
  batch: number;
  cgpa: number;
  github_username: string | null;
  github_score: number;
  leetcode_username?: string | null;
  leetcode_score?: number;
  composite_score: number;
  is_verified: boolean;
  created_at: string;
  updated_at: string;
  certifications: Certification[];
  mooc_courses: MoocCourse[];
  hackathons: Hackathon[];
  projects: Project[];
  publications: Publication[];
  internships: Internship[];
  workshops: Workshop[];
  leadership_roles: LeadershipRole[];
  connected_accounts?: ConnectedAccount[];
}

export type VerificationStatus =
  | 'PENDING'
  | 'PROCESSING'
  | 'VERIFIED'
  | 'NEEDS_CLARIFICATION'
  | 'FLAGGED_FOR_REVIEW'
  | 'REJECTED';

export interface AchievementClarification {
  id: string;
  achievement_type: string;
  achievement_id: string;
  student_id: string;
  sender: 'AI_AGENT' | 'STUDENT' | 'ADMIN';
  message: string;
  supporting_document_path?: string | null;
  supporting_url?: string | null;
  created_at: string;
}

export type InternshipEntryType = 'internship' | 'job_offer';

export type InternshipProofStage =
  | 'offer_letter'
  | 'joining_proof'
  | 'completion_certificate'
  | 'experience_letter'
  | 'payslip';

export interface DocumentForensicsMetadata {
  tamper_risk_score?: number | null;
  forensic_flags?: string[];
  extracted_urls?: string[];
  qr_payloads?: string[];
  metadata?: Record<string, unknown>;
  prompt_summary?: string;
  [key: string]: unknown;
}

export interface ExtractedMetadata {
  forensics?: DocumentForensicsMetadata | null;
  lor_forensics?: DocumentForensicsMetadata | null;
  unpaid_cap_applied?: boolean;
  offer_letter_only_hold?: boolean;
  lor_verified?: boolean;
  work_impact_score?: number | null;
  [key: string]: unknown;
}

export interface AIEvaluation {
  tier?: number;
  tier_label?: string;
  score_awarded?: number;
  confidence_score?: number;
  fraud_flag?: boolean;
  fraud_reason?: string;
  technical_justification?: string;
  justification?: string;
  actionable_tips?: string[];
  dimensions?: Record<string, number>;
  dimension_reasons?: Record<string, string>;
  inspected_files?: string[];
  crawl_signals?: Record<string, boolean>;
  authorship_signals?: Record<string, unknown>;
  crawl_error?: EvaluationCrawlError | null;
  extracted_metadata?: ExtractedMetadata | null;
  stage_history?: Array<{
    stage: string;
    label: string;
    progress_pct?: number;
    timestamp?: string;
  }>;
  [key: string]: unknown;
}

export interface TriageItem {
  id: string;
  achievement_type: string;
  student_id: string;
  student_name: string;
  registration_number: string;
  title: string;
  details: Record<string, unknown>;
  verification_status: VerificationStatus;
  score_awarded?: number | null;
  confidence_score?: number | null;
  ai_evaluation?: AIEvaluation | null;
  document_path?: string | null;
  clarifications: AchievementClarification[];
  created_at: string;
}

export interface TriageActionPayload {
  action: 'APPROVE' | 'REQUEST_CLARIFICATION' | 'REJECT';
  notes?: string;
  clarification_prompt?: string;
  score_override?: number;
}

export interface Certification {
  id: string;
  student_id: string;
  title: string;
  issuer: string;
  issue_date: string;
  expiry_date: string | null;
  credential_url: string | null;
  score: number | null;
  verification_status?: VerificationStatus;
  score_awarded?: number | null;
  confidence_score?: number | null;
  ai_evaluation?: AIEvaluation | null;
  document_path?: string | null;
  document_hash?: string | null;
  document_mime_type?: string | null;
  created_at: string;
  updated_at: string;
}

export interface MoocCourse {
  id: string;
  student_id: string;
  course_name: string;
  platform: string;
  completion_date: string;
  certificate_url: string | null;
  score: number | null;
  created_at: string;
  updated_at: string;
}

export interface Hackathon {
  id: string;
  student_id: string;
  name?: string;
  event_name?: string;
  project_title?: string;
  organizer?: string;
  year?: number;
  position: string | null;
  project_url: string | null;
  prize_amount?: number | null;
  score: number | null;
  verification_status?: VerificationStatus;
  score_awarded?: number | null;
  confidence_score?: number | null;
  ai_evaluation?: AIEvaluation | null;
  document_path?: string | null;
  document_hash?: string | null;
  document_mime_type?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: string;
  student_id: string;
  title: string;
  description: string | null;
  tech_stack: string[] | string | null;
  github_url?: string | null;
  live_url?: string | null;
  repo_url?: string | null;
  demo_url?: string | null;
  score: number | null;
  verification_status?: VerificationStatus;
  score_awarded?: number | null;
  confidence_score?: number | null;
  ai_evaluation?: AIEvaluation | null;
  created_at: string;
  updated_at: string;
}

export interface Publication {
  id: string;
  student_id: string;
  title: string;
  journal_or_conference: string;
  year?: number;
  publication_date?: string;
  doi_url?: string | null;
  doi_or_url?: string | null;
  impact_factor?: number | null;
  score: number | null;
  verification_status?: VerificationStatus;
  score_awarded?: number | null;
  confidence_score?: number | null;
  ai_evaluation?: AIEvaluation | null;
  created_at: string;
  updated_at: string;
}

export interface Internship {
  id: string;
  student_id: string;
  company?: string;
  company_name?: string;
  role: string;
  entry_type?: InternshipEntryType;
  proof_stage?: InternshipProofStage;
  duration_months?: number;
  start_date?: string | null;
  end_date?: string | null;
  certificate_url?: string | null;
  stipend_monthly?: number | null;
  ctc_annual?: number | null;
  work_summary?: string | null;
  score: number | null;
  verification_status?: VerificationStatus;
  score_awarded?: number | null;
  confidence_score?: number | null;
  ai_evaluation?: AIEvaluation | null;
  document_path?: string | null;
  document_hash?: string | null;
  document_mime_type?: string | null;
  lor_document_path?: string | null;
  lor_document_hash?: string | null;
  lor_document_mime_type?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Workshop {
  id: string;
  student_id: string;
  title: string;
  organizer: string;
  attended_date: string;
  certificate_url: string | null;
  score: number | null;
  created_at: string;
  updated_at: string;
}

export interface LeadershipRole {
  id: string;
  student_id: string;
  organization: string;
  position: string;
  start_date: string;
  end_date: string | null;
  score: number | null;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface AuthConfigResponse {
  environment: string;
  is_production: boolean;
  demo_accounts_enabled: boolean;
}

export interface StudentProfileUpdatePayload {
  name?: string;
  program?: string;
  branch?: string;
  batch?: number;
  year?: number;
  cgpa?: number;
  github_username?: string | null;
}

export interface PaginatedStudentsResponse {
  items: StudentProfile[];
  total: number;
  page: number;
  size: number;
  pages: number;
  skip?: number;
  limit?: number;
}

export interface ScoringWeight {
  version: number;
  weights: Record<string, number>;
  is_active: boolean;
  notes: string;
  created_at: string;
}

export interface DimensionBreakdown {
  name: string;
  normalized: number;
  weight: number;
  points_earned: number;
}

export interface StudentScoreBreakdown {
  composite_score: number;
  dimensions: Record<string, DimensionBreakdown>;
}

export type LeaderboardDimension = 'overall' | 'coding' | 'academics' | 'innovation';
export type LeaderboardSortBy =
  'dimension' | 'composite' | 'cgpa' | 'github' | 'leetcode' | 'innovation';
export type SortOrder = 'desc' | 'asc';

export interface LeaderboardStudentItem {
  rank: number;
  id: string;
  name: string;
  registration_number: string;
  program: string;
  branch: string;
  batch: number;
  cgpa: number;
  github_username: string | null;
  github_score: number;
  leetcode_username: string | null;
  leetcode_score: number;
  composite_score: number;
  dimension_score: number;
  is_verified: boolean;
}

export interface PodiumResponse {
  dimension: LeaderboardDimension;
  rank_1: LeaderboardStudentItem | null;
  rank_2: LeaderboardStudentItem | null;
  rank_3: LeaderboardStudentItem | null;
}

export interface LeaderboardResponse {
  items: LeaderboardStudentItem[];
  total: number;
  page: number;
  size: number;
  pages: number;
  dimension: LeaderboardDimension;
}

export interface MyRankResponse {
  overall_rank: number | null;
  cohort_rank: number | null;
  total_verified: number;
  cohort_total: number;
  composite_score: number;
  dimension_score: number;
  points_to_next: number | null;
  program: string;
  branch: string;
  batch: number;
}

export interface PublicStudentShowcase {
  id: string;
  name: string;
  registration_number: string;
  program: string;
  branch: string;
  batch: number;
  cgpa: number;
  github_username: string | null;
  github_score: number;
  leetcode_username: string | null;
  leetcode_score: number;
  composite_score: number;
  overall_rank: number | null;
  cohort_rank: number | null;
  breakdown?: Record<string, unknown>;
  certifications: Certification[];
  hackathons: Hackathon[];
  projects: Project[];
  publications: Publication[];
  internships: Internship[];
  connected_accounts: ConnectedAccount[];
}

export type LeaderboardEventType =
  | 'CONNECTED'
  | 'PONG'
  | 'SCORE_UPDATED'
  | 'PODIUM_CHANGED'
  | 'STUDENT_VERIFIED'
  | 'STUDENT_UNVERIFIED'
  | 'STUDENT_REMOVED'
  | 'FORMULA_UPDATED'
  | 'BATCH_RECALCULATION_COMPLETED'
  | 'ACHIEVEMENT_EVALUATED'
  | 'EVALUATION_STAGE';

export interface EvaluationCrawlError {
  message: string;
  error_type: string;
  status_code?: number | null;
  retryable?: boolean;
  repo_url?: string | null;
}

export interface EvaluationStageInfo {
  stage: string;
  stageLabel: string;
  progressPct?: number;
  detail?: Record<string, unknown>;
  error?: EvaluationCrawlError;
}

export interface LeaderboardEvent {
  type: LeaderboardEventType;
  timestamp?: string;
  student_id?: string;
  student_name?: string;
  registration_number?: string;
  program?: string;
  batch?: number;
  branch?: string;
  dimension?: LeaderboardDimension;
  old_score?: number;
  new_score?: number;
  old_rank?: number | null;
  new_rank?: number | null;
  rank_delta?: number;
  podium_rank?: number;
  is_verified?: boolean;
  version?: number;
  achievement_id?: string;
  achievement_type?: string;
  status?: VerificationStatus;
  stage?: string;
  stage_label?: string;
  progress_pct?: number;
  detail?: Record<string, unknown>;
  error?: EvaluationCrawlError;
  total_students?: number;
  message?: string;
}

export interface AnalyticsOverview {
  total_students: number;
  verified_students: number;
  unverified_students: number;
  verified_percentage: number;
  average_composite_score: number;
  top_composite_score: number;
  average_cgpa: number;
  total_github_connected: number;
  total_leetcode_connected: number;
}

export interface BranchComparisonItem {
  branch: string;
  student_count: number;
  avg_composite_score: number;
  avg_cgpa: number;
  avg_github_score: number;
  avg_leetcode_score: number;
  top_score: number;
}

export interface BatchTrendItem {
  batch: number;
  student_count: number;
  avg_composite_score: number;
  avg_cgpa: number;
  top_score: number;
}

export interface ScoreDistributionItem {
  bracket: string;
  label: string;
  student_count: number;
  percentage: number;
}

export interface DimensionAverageItem {
  dimension: string;
  label: string;
  average_score: number;
}

export interface AnalyticsDashboardResponse {
  overview: AnalyticsOverview;
  branches: BranchComparisonItem[];
  batches: BatchTrendItem[];
  distribution: ScoreDistributionItem[];
  dimensions: DimensionAverageItem[];
}
