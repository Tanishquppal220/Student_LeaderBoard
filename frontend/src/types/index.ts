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

export interface Certification {
  id: string;
  student_id: string;
  title: string;
  issuer: string;
  issue_date: string;
  expiry_date: string | null;
  credential_url: string | null;
  score: number | null;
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
  event_name: string;
  project_title: string;
  position: string | null;
  project_url: string | null;
  score: number | null;
  created_at: string;
  updated_at: string;
}

export interface Project {
  id: string;
  student_id: string;
  title: string;
  description: string | null;
  tech_stack: string | null;
  repo_url: string | null;
  demo_url: string | null;
  score: number | null;
  created_at: string;
  updated_at: string;
}

export interface Publication {
  id: string;
  student_id: string;
  title: string;
  journal_or_conference: string;
  publication_date: string;
  doi_or_url: string | null;
  score: number | null;
  created_at: string;
  updated_at: string;
}

export interface Internship {
  id: string;
  student_id: string;
  company_name: string;
  role: string;
  start_date: string;
  end_date: string | null;
  certificate_url: string | null;
  score: number | null;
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
  top_badges: string[];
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
  top_badges: string[];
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
  | 'BATCH_RECALCULATION_COMPLETED';

export interface LeaderboardEvent {
  type: LeaderboardEventType;
  timestamp?: string;
  student_id?: string;
  student_name?: string;
  registration_number?: string;
  program?: string;
  branch?: string;
  batch?: number;
  dimension?: LeaderboardDimension;
  old_score?: number;
  new_score?: number;
  old_rank?: number | null;
  new_rank?: number | null;
  rank_delta?: number;
  podium_rank?: number;
  is_verified?: boolean;
  version?: number;
  total_students?: number;
  message?: string;
}

export type BadgeTier = 'bronze' | 'silver' | 'gold' | 'platinum';
export type BadgeCategory =
  'academics' | 'coding' | 'innovation' | 'leadership' | 'honors';

export interface BadgeDefinition {
  id: string;
  name: string;
  category: BadgeCategory;
  tier: BadgeTier;
  description: string;
  icon: string;
  criteria: string;
  is_unlocked: boolean;
  progress_percentage: number;
}

export interface StudentBadgesResponse {
  student_id: string;
  student_name: string;
  earned_badges: BadgeDefinition[];
  all_badges: BadgeDefinition[];
  total_unlocked: number;
  total_available: number;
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
