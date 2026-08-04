# API Contract — Global AI Job Intelligence Platform (Phase 1)

All microservices expose Swagger UI at `/docs` and an OpenAPI spec at `/openapi.json`.
Requests are proxied through the API Gateway (`http://localhost:8000`) unless noted.

## Common conventions

- **Base URL**: `http://localhost:8000` (gateway). Inside Docker Compose, services call each other as `http://<service>:8000`.
- **Auth**: All routes except public ones require `Authorization: Bearer <access_token>`.
- **Public**: `/health`, `/auth/login`, `/auth/register`, `/auth/refresh`, `/metrics`, `/docs`, `/redoc`, `/openapi.json`.
- **Errors**: every error returns
  ```json
  { "error": { "code": "string", "message": "string" } }
  ```
  with a non-2xx status. Common codes: `not_found`, `unauthorized`, `validation`, `conflict`, `upstream_error`, `llm_json_error`, `missing_llm_key`, `dependency_missing`.
- **Pagination**: list endpoints accept `limit` (max 100) where applicable.
- **Auth tokens**:
  - Access token TTL: 900s; Refresh token TTL: 604800s (`jwt_secret` signed, HS256 default).
  - On `401` from a proxied route, the client should refresh via `POST /auth/refresh` and retry once.

---

## Auth service (`/auth`) — port 8001

| Method | Path            | Auth | Request body                                                     | Response                              |
| ------ | --------------- | ---- | ---------------------------------------------------------------- | ------------------------------------- |
| POST   | `/auth/register` | no   | `{ "email": EmailStr, "password": str }`                         | `TokenResponse`                       |
| POST   | `/auth/login`    | no   | `{ "email": EmailStr, "password": str }`                         | `TokenResponse`                       |
| POST   | `/auth/refresh`  | no   | `{ "refresh_token": str }`                                       | `TokenResponse`                       |
| GET    | `/auth/me`       | yes  | —                                                                | `UserOut`                             |

`TokenResponse`: `{ "access_token": str, "refresh_token": str, "token_type": "bearer", "user": { UserOut } }`
`UserOut`: `{ "id": int, "email": EmailStr, "created_at": datetime }`
`UserResponse`: `{ id, email, name, created_at, updated_at }`

Errors: `401` invalid/expired token, `409` email already exists.

## Users — port 8002

| Method | Path                    | Auth | Request body                                                          | Response           |
| ------ | ----------------------- | ---- | -------------------------------------------------------------------- | ------------------ |
| GET    | `/users/me/profile`     | yes  | —                                                                    | `ProfileOut`       |
| PATCH  | `/users/me/profile`     | yes  | `{ resume_text?, skills?, locations?, employment_types?, remote?, seniority?, min_salary? }` | `ProfileOut` |
| GET    | `/users/me/preferences` | yes  | —                                                                    | `PreferencesOut`   |
| PUT    | `/users/me/preferences` | yes  | full `UserPreferences` payload                                       | `PreferencesOut`   |

Users are resolved from the JWT `sub`. Profile is auto-created on first access.

## Companies — port 8004

| Method | Path                           | Auth | Request body                      | Response            |
| ------ | ------------------------------ | ---- | ---------------------------------- | ------------------- |
| GET    | `/companies`                   | yes  | — query: `limit?`                 | `list[CompanyOut]`  |
| POST   | `/companies`                   | yes  | `{ "name", "description", "website_url"? }` | `CompanyOut` (201)  |
| GET    | `/companies/{id}`              | yes  | —                                  | `CompanyOut`        |
| POST   | `/companies/discover`          | yes  | `{ "limit" }` (default 20)         | `{ "discovered": int, "companies": [...] }` |
| GET    | `/companies/{id}/career-pages` | yes  | —                                  | `list[CareerPageOut]` |

## Career pages — `/career-pages` — port 8005

| Method | Path | Auth | Body | Response |
| ------ | ---- | ---- | ---- | -------- |
| GET  | `/career-pages`       | yes  | — | `list[CareerPageOut]` |
| POST | `/career-pages`             | yes  | `{ "company_id": int, "url": HttpUrl, "ats_type"? }` | `CareerPageOut` (201) |
| PATCH| `/career-pages/{id}`       | yes  | partial `CareerPageUpdate` | `CareerPageOut` |
| POST | `/career-pages/{id}/check` | yes  | — | `{ "page_id", "ats_type", "http_status", "jobs_found" }` |
| POST | `/career-pages/detect`     | yes  | `{ "url": HttpUrl }` | `{ "url", "ats_type" }` |
| GET  | `/career-monitor/health`   | no  | — | `{ "status", "url", "ats_type" }` for the default test page |

`CareerPageOut`: `{ id, company_id, url, ats_type, is_enabled, poll_interval_seconds, last_run_at?, last_status? }`

## Jobs — `/jobs` — port 8006

| Method  | Path | Auth | Query params | Response |
| ------ | ---- | ---- | ---- | -------- |
| GET | `/jobs` | yes | `q?`, `limit?` (1..100), `offset?`, `remote?` bool, `days?`, `sort?` (newest|score) | `list[JobOut]` |
| GET | `/jobs/{id}`  | yes | — | `JobOut` |
| GET | `/jobs/sources` | yes | — | `list[JobSourceOut]` |
| POST| `/jobs/sources/{slug}/sync` | yes | `{ "limit"? }` (default 50) | `{ "source": slug, "jobs_collected": int }` |
| GET | `/jobs/connectors` | yes | — | `list[{ slug, name, priority, enabled }]` |

`JobOut`: `{ id, title, company_name, location, remote, published_at, description, apply_url, source_slug, salary_min, salary_max, salary_currency, employment_type, skills, seniority, source_id? }`
`JobSourceOut`: `{ id, slug, name, url, enabled, priority, last_run_at?, last_status?, jobs_found }`

## ATS detection — `/ats` — port 8007

| Method | Path              | Auth | Body | Response |
| ------ | ---- | ---- | ---- | -------- |
| GET  | `/ats/types`           | yes  | — | `list[AtsTypeOut]` |
| POST | `/ats/detect`          | yes  | `{ "url": HttpUrl }` | `{ "ats_type": str, "confidence": float, "matched_on": str }` |
| POST | `/ats/detect-html`     | yes  | `{ "html": str }` | `{ "ats_type": str, "confidence": float }` |
| GET  | `/ats/fingerprints`    | yes  | — | list of `{ "ats_type", "patterns", "score" }` |

Detected ATS types: `greenhouse`, `lever`, `ashby`, `smartrecruiters`, `workday`, `oracle`, `sa​​p`, `bamboohr`, `icims`, `zoho`, `generic`.

## Job parsing — `/parsing` — port 8008

| Method | Path | Auth | Body | Response |
| ------ | ---- | ---- | ---- | -------- |
| POST | `/parsing/extract`   | yes  | `ParseRequest`: `{ "payload": { "raw_job": dict } }` | `ParseResponse` |
| POST | `/parsing/normalize` | yes  | `{ "title", "company", "location"?, "description"?, "skills"? }` | normalized job fields |
| POST | `/parsing/skills`    | yes  | `{ "text": str }` | `{ "skills": [str] }` |

`ParseResponse`: normalized salary (`salary_min/max/currency/period/raw`), experience, remote flag, employment type, skills, description-consistent location.

## AI processing — `/ai` — port 8009

| Method  Path  | Auth | Body | Response |
| ------ | ---- | ---- | ---- |
| POST   | `/ai/analyze`     | yes  | `Job` fields (title, company_name, description, skills…) | AI job analysis |
| GET    | `/ai/queue/stats` | yes  | — | `{ queued, processing, done, total, last_ts? }` |
| GET    | `/ai/embeddings/{job_id}` | yes  | —  | `{ job_id, has_embedding, dimensions }` |
| POST   | `/ai/embed`           | yes  | `{ "text": str }`       | `{ "dimensions": int, "piece": "embedding" }` (truncated for response size) |
| POST   | `/ai/process/{job_id}` | yes  | — | `{ "job_id", "status": "analyzed|embedded|completed", ... }` |
| GET    | `/ai/model`           | yes  | — | `{ provider, model, embedding_provider, embedding_model }` |

Analysis output depends on `ANALYSIS_KEYS`: summary, skills_required, skills_preferred, seniority (entry|mid|senior|lead), difficulty (1-5), competition (1-5), interview_difficulty (1-5), tech_stack, keywords.

## Matching — `/matching` — port 8010

| Method | Path | Auth | Query | Response |
|---|---|---|---|---|
| GET | `/matching/jobs`        | yes | `user_id:int`, `threshold?` (0-100), `limit?` (≤100) | `list[MatchResultOut]` |
| GET | `/matching/jobs/{job_id}` | yes | `user_id:int` | `MatchResultOut` |
| GET | `/matching/profile/{user_id}/embedding` | yes | — | `{ user_id, has_embedding, dimensions }` |

`MatchResultOut`: `{ job: JobOut, score: float, missing_skills: [str], interview_difficulty: float, resume_compatibility: float, priority: "critical"|"high"|"medium"|"low", breakdown: { "embedding": float, "skills": float, "filters": float, "seniority": float } }`

Score formula: embedding 40%, skills 25%, filters 20%, seniority 15%. Priority tiers: critical ≥ 80, high ≥ 65, medium ≥ 50, else low.

## Notifications — `/notifications` — port 8011

| Method | Path | Auth | Body | Response |
|---|---|---|---|---|
| GET  | `/notifications`           | yes | — | `list[NotificationOut]` |
| POST | `/notifications/prepare`   | yes | `{ "user_id", "job_id", "match_score", "channels": ["email","desktop","telegram","discord","push"] }` | `NotificationOut` (201) |
| GET  | `/notifications/stats`     | yes | — | `{ total, pending, delivered, failed }` |

`NotificationOut`: `{ id, user_id, job_id, channel, status, payload, created_at }`
Phase 1 only prepares UI/prepares records; actual sending is deferred to the notification worker in Phase 2.

## Scheduler — `/scheduler` — port 8003

| Method | Path | Request Body | Response |
|---|---|---|---|
| GET  | `/scheduler/status`              | — query `now?` | `{ now, due_pages, due_sources, wakeup_after? }` |
| GET  | `/scheduler/runs`               | `days?` | `list[{ run_id, source_id, url, status, jobs_found, started_at, errors }]` |
| POST | `/scheduler/trigger/source/{id}` | `{"force": bool}` (default false) | `{ triggered: true, ref? }` |
| POST | `/scheduler/trigger/pages`      | `{"force": bool}` | `{ triggered: n, refs: [] }` |
| GET  | `/scheduler/queue`              | — | `{ queue: {slug: {run_id,…}}, active, last_run, last_error }` |

Polling windows: P1 30s, P2 2m, P3 10m, P4 30m.

## Analytics — `/analytics` — port 8012

| Method | Path | Request | Response |
| ------ | ---- | ---- | -------- |
| GET | `/analytics/overview`       | — | `{ total_jobs, jobs_today, jobs_week, sources, new_companies, careertrackers, pending_notifications }` |
| GET | `/analytics/timeline`       | `days` | `{ dates: [], jobs: [], notifications: [] }` |
| GET | `/analytics/top-sources`    | `top?` | `{ sources, jobs_per_source, total_jobs }` |
| GET | `/analytics/failed-scrapers`| —     | `{ recent_failures, failed_sources }` |

## Logs — `/logs` — port 8013

| Method | Path | Body / query | Description |
|---|---|---|---|
| POST | `/logs/ingest`   | `LogIngestRequest: { level, message, service?, extra? }` | 202 accepted, async into LogRecord |
| GET  | `/logs/search`   | `level? service? q? limit?` | `{ total, logs: [...] }` |
| GET  | `/logs/stats`    | — | `{ total_24h, by_level: {debug, info, warning, error, critical} }` |

## Common / system endpoints

- `GET /health` — on every service: `{ status, checks: {db: bool, redis: bool}, uptime_seconds }`
- `GET /metrics` — Prometheus text format (each service + gateway)
- `GET /` — service identification: `{ service, status: "ok", docs: "/docs" }`
- `GET /services` — gateway only: lists route prefix → service mapping and upstream base

## Pagination / list defaults

- Most list endpoints accept `limit` (cap 100) and `offset`; jobs additionally support `sort=score` for matching.
- Analytics `timeline` defaults to last 14 days but is bounded at 90.