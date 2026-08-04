# Global AI Job Intelligence Platform

Enterprise-grade, AI-powered job intelligence platform that continuously monitors job portals, ATS systems, and company career pages. Detects relevant jobs fast, processes them intelligently, ranks them, and prepares them for instant notification and application workflows.

> **Phase 1 scope**: Foundation + Job Intelligence Engine. Auto-apply and AI resume customization arrive in later phases.

## Architecture

Microservices, each independently configurable, containerized, health-checked, logged, retried, and unit-tested:

| Service | Port | Responsibility |
|---|---|---|
| api-gateway | 8000 | Routing, auth middleware, aggregated health |
| auth | 8001 | Registration, login, JWT |
| users | 8002 | Profiles, preferences |
| scheduler | 8003 | Adaptive polling schedules, run bookkeeping |
| company-discovery | 8004 | Crunchbase / YC / GitHub / Product Hunt discovery |
| career-monitor | 8005 | Career page monitoring, adaptive polling strategy |
| job-collection | 8006 | Job collection across 24 connectors |
| ats-detection | 8007 | ATS fingerprinting (Greenhouse, Lever, Workday, ...) |
| job-parsing | 8008 | Extraction + normalization |
| ai-processing | 8009 | OpenAI / local Llama analysis, embeddings |
| matching | 8010 | Match scoring, missing skills, difficulty |
| notifications | 8011 | Notification preparation queue (no sending yet) |
| analytics | 8012 | Dashboard aggregates |
| logs | 8013 | Structured log ingestion + search |
| worker | - | Celery pipeline (poll, process, match) |

## Stack

Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL · Redis · Celery · RabbitMQ · OpenSearch · Qdrant · MinIO · Playwright · OpenAI + local Llama · Next.js · TypeScript · TailwindCSS · shadcn/ui · Docker · Prometheus · Grafana · Loki

## Quick start

```bash
cp .env.example .env
docker compose up -d --build        # full stack
docker compose up -d postgres redis rabbitmq qdrant minio loki prometheus grafana
make migrate                        # or: docker compose exec postgres psql ...
make seed                           # demo data + 24 connectors registered
```

- API gateway + docs: http://localhost:8000
- Grafana: http://localhost:3000 (admin/admin)
- MinIO console: http://localhost:9001 (minioadmin/minioadmin)
- RabbitMQ console: http://localhost:15672 (guest/guest)

## Dashboard (frontend)

Next.js 16 + TypeScript + Tailwind v4 + shadcn/ui, speaking to the API gateway:

```bash
cd frontend
cp .env.example .env.local   # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install
npm run dev                  # http://localhost:3001
```

Pages: Overview, Jobs, Matches, Career Pages, Sources, AI Queue, Scheduler. Sign in with the seeded demo user `demo@jobintel.ai` / `Demo@12345`.

## Repository layout

```
backend/        alembic migrations, test tooling
services/       14 microservices + worker
shared/         shared engine package (models, connectors, AI, matching)
frontend/       Next.js dashboard
docker/         Dockerfile + build helpers
infra/          prometheus / grafana / loki configuration
k8s/            kubernetes manifests
docs/           API contract, architecture
tests/          engine unit tests
scripts/        dev, seed, check tooling
```

## Engineering practices

SOLID · dependency injection · repository pattern · service layer · async I/O · Pydantic v2 · type hints · structured JSON logging (stdout + Loki) · environment-driven config · no hardcoded secrets · retries with exponential backoff + jitter on every external call · health endpoints on every service · Prometheus metrics on every service.
