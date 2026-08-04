import type {
  CareerPage,
  Company,
  ConnectorInfo,
  DetectedPage,
  FailedScraper,
  Job,
  JobSource,
  LogStats,
  MatchResult,
  Notification,
  NotificationStats,
  Overview,
  Preferences,
  Profile,
  QueueStats,
  SchedulerStatus,
  SchedulerRun,
  Timeline,
  TokenResponse,
  TopSources,
  User,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const ACCESS_KEY = "ji_access";
const REFRESH_KEY = "ji_refresh";

function getTokens(): { access: string | null; refresh: string | null } {
  if (typeof window === "undefined") return { access: null, refresh: null };
  return {
    access: window.localStorage.getItem(ACCESS_KEY),
    refresh: window.localStorage.getItem(REFRESH_KEY),
  };
}

async function doRequest<T>(
  path: string,
  init: RequestInit = {},
  retried = false,
): Promise<T> {
  const { access, refresh } = getTokens();
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("content-type")) {
    headers.set("content-type", "application/json");
  }
  if (access) headers.set("authorization", `Bearer ${access}`);

  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (response.status === 401 && refresh && !retried) {
    const refreshed = await refreshAccess(refresh);
    if (refreshed) return doRequest<T>(path, init, true);
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const message =
      (body as { error?: { message?: string } })?.error?.message ??
      `Request failed (${response.status})`;
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export interface AuthUser {
  access: string;
  refresh: string;
  user: User;
}

async function refreshAccess(refresh: string): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE}/auth/refresh`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!response.ok) {
      logout();
      return false;
    }
    const data = (await response.json()) as TokenResponse;
    setTokens(data);
    return true;
  } catch {
    return false;
  }
}

export function setTokens(data: TokenResponse): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ACCESS_KEY, data.access_token);
  window.localStorage.setItem(REFRESH_KEY, data.refresh_token);
}

export function logout(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
}

export const api = {
  async login(email: string, password: string): Promise<TokenResponse> {
    const data = await doRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setTokens(data);
    return data;
  },

  async register(email: string, password: string): Promise<TokenResponse> {
    const data = await doRequest<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setTokens(data);
    return data;
  },

  overview: () => doRequest<Overview>("/analytics/overview"),
  me: () => doRequest<User>("/auth/me"),
  timeline: (days = 14) =>
    doRequest<Timeline>(`/analytics/timeline?days=${days}`),
  topSources: (top = 8) =>
    doRequest<TopSources>(`/analytics/top-sources?top=${top}`),
  failedScrapers: () =>
    doRequest<FailedScraper[]>("/analytics/failed-scrapers"),
  logStats: () => doRequest<LogStats>("/logs/stats"),
  schedulerStatus: () => doRequest<SchedulerStatus>("/scheduler/status"),
  schedulerRuns: () => doRequest<SchedulerRun[]>("/scheduler/runs"),
  triggerPages: () =>
    doRequest<{ triggered: number }>("/scheduler/trigger/pages", {
      method: "POST",
      body: JSON.stringify({ force: false }),
    }),
  queueStats: () => doRequest<QueueStats>("/ai/queue/stats"),

  jobs: (params: Record<string, string> = {}) => {
    const qs = new URLSearchParams(params).toString();
    return doRequest<Job[]>(qs ? `/jobs?${qs}` : "/jobs");
  },
  jobSources: () => doRequest<JobSource[]>("/jobs/sources"),
  connectors: () => doRequest<ConnectorInfo[]>("/jobs/connectors"),
  syncSource: (slug: string, limit = 50) =>
    doRequest<{ source: string; jobs_collected: number }>(
      `/jobs/sources/${slug}/sync`,
      { method: "POST", body: JSON.stringify({ limit }) },
    ),

  matches: (userId: number, threshold = 0, limit = 50) =>
    doRequest<MatchResult[]>(
      `/matching/jobs?user_id=${userId}&threshold=${threshold}&limit=${limit}`,
    ),

  careerPages: () => doRequest<CareerPage[]>("/career-pages"),
  addCareerPage: (payload: { company_id: number; url: string; ats_type_id?: number }) =>
    doRequest<CareerPage>("/career-pages", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  checkCareerPage: (id: number) =>
    doRequest<{ enqueued: boolean; page_id: number }>(`/career-pages/${id}/check`, {
      method: "POST",
    }),
  detectCareerPage: (url: string) =>
    doRequest<DetectedPage>("/career-pages/detect", {
      method: "POST",
      body: JSON.stringify({ url }),
    }),
  companies: () => doRequest<Company[]>("/companies"),
  createCompany: (payload: { name: string; website?: string; career_url?: string }) =>
    doRequest<Company>("/companies", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  notifications: () => doRequest<Notification[]>("/notifications"),
  notificationStats: () =>
    doRequest<NotificationStats>("/notifications/stats"),

  profile: () => doRequest<Profile>("/users/me/profile"),
  preferences: () => doRequest<Preferences>("/users/me/preferences"),
};