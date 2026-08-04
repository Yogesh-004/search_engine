export interface User {
  id: number;
  email: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface Overview {
  total_jobs: number;
  jobs_today: number;
  jobs_week: number;
  sources: number;
  new_companies: number;
  careertrackers: number;
  pending_notifications: number;
}

export interface TimelinePoint {
  date: string;
  jobs: number;
  notifications: number;
}

export interface Timeline {
  dates: string[];
  jobs: number[];
  notifications: number[];
}

export interface TopSource {
  slug: string;
  count: number;
}

export interface TopSources {
  sources: TopSource[];
  jobs_per_source: number;
  total_jobs: number;
}

export interface FailedScraper {
  source: string;
  url: string;
  errors: unknown[];
  last_run_at: string;
}

export interface Job {
  id: number;
  title: string;
  company_name: string;
  location: string;
  remote: boolean;
  published_at: string | null;
  description: string | null;
  apply_url: string | null;
  source_slug: string;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  employment_type: string | null;
  skills: string[];
  seniority: string | null;
}

export interface MatchBreakdown {
  embedding: number;
  skills: number;
  filters: number;
  seniority: number;
}

export interface MatchResult {
  job: Job;
  score: number;
  missing_skills: string[];
  interview_difficulty: number;
  resume_compatibility: number;
  priority: "critical" | "high" | "medium" | "low";
  breakdown: MatchBreakdown;
}

export interface CareerPage {
  id: number;
  company_id: number;
  company_name: string;
  url: string;
  ats_slug: string;
  is_enabled: boolean;
  check_interval_seconds: number;
  last_checked_at: string | null;
  last_status: string | null;
}

export interface Company {
  id: number;
  name: string;
  domain: string;
  website: string;
  career_url: string;
  ats_type_id: number | null;
  industry: string;
  size_range: string;
  priority: number;
  is_enabled: boolean;
  created_at: string;
}

export interface JobSource {
  id: number;
  slug: string;
  name: string;
  url: string;
  enabled: boolean;
  priority: number;
  last_run_at: string | null;
  last_status: string | null;
  jobs_found: number;
}

export interface ConnectorInfo {
  slug: string;
  name: string;
  priority: number;
  enabled: boolean;
}

export interface DetectedPage {
  url: string;
  final_url: string;
  ats_slug: string;
}

export interface Notification {
  id: number;
  user_id: number;
  job_id: number | null;
  channel: string;
  status: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface NotificationStats {
  total: number;
  pending: number;
  delivered: number;
  failed: number;
}

export interface SchedulerStatus {
  now: string;
  due_pages: number;
  due_sources: number;
  wakeup_after?: number;
}

export interface SchedulerRun {
  run_id: number;
  source_id: number | null;
  url: string;
  status: string;
  jobs_found: number;
  started_at: string | null;
  errors: unknown[];
}

export interface QueueStats {
  queued: number;
  processing: number;
  done: number;
  total: number;
  last_ts?: string;
}

export interface LogStats {
  total_24h: number;
  by_level: Record<string, number>;
}

export interface Profile {
  user_id: number;
  resume_text: string | null;
  skills: string[];
  locations: string[];
  employment_types: string[];
  remote: boolean;
  seniority: string | null;
  min_salary: number | null;
  embedding_dimensions?: number;
}

export interface Preferences {
  user_id: number;
  channels: string[];
  match_threshold: number;
  max_per_day: number;
  notify_remote: boolean;
}
