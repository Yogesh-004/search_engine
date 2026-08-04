# Architecture — Global AI Job Intelligence Platform (Phase 1)

## 1. High-level flow

```
[Job boards / ATSs]  (LinkedIn, Indeed, Naukri, Foundit, Greenhouse, Lever, Ashby, ...)
        |
        | connectors (httpx / Playwright / RSS)
        v
[Job collection / career monitor / company discovery]  ── celery beat (every 30s-30m per priority)
        |
        v
[ATS detection] ── fingerprints on HTML/URL
        |
        v
[Job parsing] ── normalize: salary (LPA/lakh/cr, $, ₹, per-mo/yr), experience, remote, employment type, skills
        |
        v
[Dedup] ── posting_id + content hash (jobs.jobs table, job_versions on change)
        |
        v
[AI processing] ── LLM analysis (OpenAI | Ollama) + embeddings (Sentence-Transformers | OpenAI API) -> Qdrant
        |
        v
[Matching engine] ── embedding 40% + skills 25% + filters 20% + seniority 15% -> priority tiers
        |
        v
[Notifications queue] ── prepared records (email/desktop/telegram/discord/push), sent in Phase 2
        |
        v
[Frontend dashboard] (Next.js + shadcn/ui) ── reads via gateway -> analytics service
```

## 2. Services (14) and ports

| Service | Container port | Host port | Role |
|---|---|---|---|
| api-gateway | 8000 | 8000 | Auth enforcement + reverse proxy to services |
| auth | 8000 | 8001 | Register/login/refresh/me |
| users | 8000 | 8002 | Profile + preferences CRUD |
| scheduler | 8000 | 8003 | Celery beat dispatch state, trigger endpoints |
| company-discovery | 8000 | 8004 | Companies CRUD + discovery (YC, GitHub, Crunchbase, Product Hunt) |
| career-monitor | 8000 | 8005 | Career page CRUD + ATS auto-detect + check |
| job-collection | 8000 | 8006 | Job queries, source sync, connector listing |
| ats-detection | 8000 | 8007 | ATS fingerprint detection |
| job-parsing | 8000 | 8008 | Raw → normalized extraction |
| ai-processing | 8000 | 8009 | LLM analysis, embeddings, queue stats |
| matching | 8000 | 8010 | Scoring endpoints |
| notifications | 8000 | 8011 | Prepare notification records |
| analytics | 8000 | 8012 | Overview/timeline/top-sources/failed-scrapers |
| logs | 8000 | 8013 | Structured log ingest/search/stats |
| worker | — | — | Celery worker + beat (all tasks) |

Every service exposes: `/health`, `/metrics`, `/docs`, and error envelope `{"error": {code, message}}`.

## 3. Shared engine package (`shared/shared`)

Single source of truth for models, schemas, connectors, algorithms.

```
shared/
  core/         config (pydantic-settings), logging (JSON + Loki), db (async SQLAlchemy 2),
                redis cache, health router, errors, retry (tenacity), security (JWT/PBKDF2), metrics
  models/       SQLAlchemy ORM: users, user_profiles, user_preferences, companies, career_pages,
                ats_types, jobs, job_versions, job_sources, job_embeddings, skills, notifications,
                logs, scrape_runs, processing_queue
  schemas/      Pydantic v2 request/response models
  connectors/   base, html, rss, scraper (Playwright), greenhouse, lever, ashby, workday,
                smartrecruiters, remoteok, zoho, weremotely, linkedin, indeed, glassdoor,
                platforms (naukri, foundit, wellfound, cutshort, instahyre, hirist, monster,
                angellist, taleo, successfactors, bamboohr, icims) + registry
  ats/          detector (10 fingerprints) + parsers (greenhouse, lever, ashby, smartrecruiters,
                generic_html, dynamic factory)
  jobs/         extractor (salary/experience/remote/visa/employment-type/skills heuristics) + dedup
  ai/           llm client (OpenAI + Ollama, JSON mode), embeddings (local + API, cosine),
                qdrant vector store, processing pipeline
  matching/     scoring engine + async service
  company/      discovery sources
  notifications/ prepare queue
  analytics/    aggregation queries
  celery_app/   app + beat schedule + tasks (poll_source, poll_career_page, process_job,
                match_and_notify, discover_companies)
```

## 4. Data model (key relations)

```
users 1─1 user_profiles
users 1─1 user_preferences
companies 1─n career_pages
career_pages n─1 ats_types
job_sources n─1 connectors (slug)
jobs n─1 job_sources; jobs 1─n job_versions; jobs 1─1 job_embeddings
jobs n─n skills
notifications n─1 users; n─1 jobs
scrape_runs n─1 job_sources  (per-run status)
processing_queue n─1 jobs    (pipeline state machine)
```

Tables are auto-created on startup (`auto_create_tables=true`); Alembic (`backend/migrations`) is the source-of-truth for schema evolution (`0001_initial.py`).

## 5. Background pipeline (Celery)

- Broker: RabbitMQ; worker runs `celery -A shared.celery_app.app worker -B` (beat embedded).
- Beat schedule: career pages every 30s, company discovery every 6h. Per-source cadence decided by scheduler from `poll_interval_seconds` (P1 30s … P4 30m).
- Tasks: `poll_source`, `poll_career_page` (fetch → parse → dedup → store), `process_job` (analyze → embed → Qdrant upsert → priority), `match_and_notify`, `discover_companies`.
- Reliability: `acks_late`, `prefetch=1`, per-task retry with backoff, scrape_run tracking with errors.

## 6. Matching

- Embedding similarity (cosine) between job and user-profile embeddings — 40% of score.
- Skill overlap (required skills weighted, preferred secondary) — 25%.
- Hard filters (remote, location, employment type, seniority, salary) — 20%.
- Seniority alignment — 15%.
- Priority tiers: critical ≥ 80, high ≥ 65, medium ≥ 50, low < 50.
- Output includes missing skills + interview difficulty + resume compatibility + per-component breakdown.

## 7. AI providers

- `LLM_PROVIDER=openai|llama`; `EMBEDDING_PROVIDER=api|local` — all runtime-configurable via env.
- Local path: Ollama chat completions (OpenAI-compatible `/v1`) + sentence-transformers embeddings (all-MiniLM-L6-v2, 384d) — fully offline.
- Analysis always requested in strict JSON via `response_format={"type": "json_object"}` with validated key allowlist.

## 8. Security

- PBKDF2-HMAC-SHA256 (600k iterations) password hashing.
- JWT HS256 access (15m) + refresh (7d); gateway enforces on all routes except public.
- Per-service auth bypass via `AUTH_ENABLED=false` only in local dev.

## 9. Observability

- Prometheus metrics per service (`/metrics`, `prometheus-fastapi-instrumentator` + custom counters for scrape runs and notification queue).
- Loki log aggregation (JSON formatter + LokiHandler pushing batches).
- Grafana dashboard `jobintel-overview` (Prometheus + Loki datasources).
- `/health` checks: db, redis.

## 10. Deployment

- Docker Compose: full stack (PostgreSQL 16, Redis 7, RabbitMQ 3, OpenSearch 2, Qdrant, MinIO, Loki, Prometheus, Grafana + 14 services + worker). Single `docker/Dockerfile.service` with `ARG SERVICE`.
- Kubernetes: `k8s/` manifests (planned in Phase 1 completion).
- CI/CD: GitHub Actions (ruff, pytest, compileall, docker build) — planned.

## 11. Config

All env vars documented in `.env.example`. Critical ones:

```
DATABASE_URL, REDIS_URL, RABBITMQ_URL, QDRANT_URL, QDRANT_COLLECTION,
LLM_PROVIDER, OPENAI_API_KEY, OPENAI_MODEL, OPENAI_EMBEDDING_MODEL,
EMBEDDING_PROVIDER, EMBEDDING_MODEL, LLAMA_BASE_URL, LLAMA_MODEL,
JWT_SECRET, JWT_ALGORITHM, ACCESS_TOKEN_TTL, REFRESH_TOKEN_TTL, AUTH_ENABLED,
LOKI_URL, UPSTREAMS, plus connector credentials (linkedin_*, glassdoor_*, indeed_*, zoho_*,
crunchbase_api_key, producthunt_token, github_token)
```
