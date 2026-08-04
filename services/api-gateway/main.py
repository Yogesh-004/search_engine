from __future__ import annotations

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from prometheus_fastapi_instrumentator import Instrumentator

from shared.core.config import get_settings
from shared.core.db import ping_db
from shared.core.errors import UnauthorizedError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.core.security import decode_token, extract_token

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()

ROUTES: dict[str, str] = {
    "auth": "auth",
    "users": "users",
    "scheduler": "scheduler",
    "companies": "company-discovery",
    "career-pages": "career-monitor",
    "career-monitor": "career-monitor",
    "jobs": "job-collection",
    "ats": "ats-detection",
    "parsing": "job-parsing",
    "ai": "ai-processing",
    "matching": "matching",
    "notifications": "notifications",
    "analytics": "analytics",
    "logs": "logs",
}

PUBLIC_PREFIXES = (
    "/health",
    "/auth/login",
    "/auth/register",
    "/auth/refresh",
    "/metrics",
    "/docs",
    "/openapi.json",
    "/redoc",
)

_UPSTREAMS: dict[str, str] | None = None


def _upstreams() -> dict[str, str]:
    global _UPSTREAMS
    if _UPSTREAMS is not None:
        return _UPSTREAMS
    upstreams: dict[str, str] = {}
    for item in settings.upstreams.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" in item:
            name, port = item.rsplit(":", 1)
            upstreams[name.strip()] = f"http://{name.strip()}:{port}"
    _UPSTREAMS = upstreams
    return upstreams


async def _service_url(prefix: str) -> str | None:
    service = ROUTES.get(prefix)
    if service is None:
        return None
    base = _upstreams().get(service)
    if base is None:
        base = f"http://localhost:{_DEFAULT_PORTS.get(service, 8000)}"
    return base


_DEFAULT_PORTS = {
    "auth": 8001,
    "users": 8002,
    "scheduler": 8003,
    "company-discovery": 8004,
    "career-monitor": 8005,
    "job-collection": 8006,
    "ats-detection": 8007,
    "job-parsing": 8008,
    "ai-processing": 8009,
    "matching": 8010,
    "notifications": 8011,
    "analytics": 8012,
    "logs": 8013,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="api-gateway", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path
    if settings.auth_enabled and not any(path.startswith(p) for p in PUBLIC_PREFIXES):
        token = await extract_token(request)
        if token:
            try:
                decode_token(token, expected_type="access")
            except UnauthorizedError:
                return JSONResponse(
                    status_code=401,
                    content={"error": {"code": "unauthorized", "message": "invalid token"}},
                )
        else:
            return JSONResponse(
                status_code=401,
                content={"error": {"code": "unauthorized", "message": "missing bearer token"}},
            )
    return await call_next(request)


async def _proxy(request: Request, prefix: str, service: str) -> Response:
    base = _upstreams().get(service) or f"http://localhost:{_DEFAULT_PORTS.get(service, 8000)}"
    path = request.url.path
    if path.startswith(f"/{prefix}"):
        path = path[len(prefix) + 1 :]
    target = f"{base}/{path}"
    if request.url.query:
        target = f"{target}?{request.url.query}"

    headers = dict(request.headers)
    headers.pop("host", None)
    headers.pop("content-length", None)

    body = await request.body()
    try:
        async with httpx.AsyncClient(timeout=90.0, follow_redirects=False) as client:
            response = await client.request(
                request.method,
                target,
                headers=headers,
                content=body,
            )
    except httpx.HTTPError as exc:
        logger.error(
            "upstream proxy failed", extra={"service": service, "path": path, "error": str(exc)}
        )
        return JSONResponse(
            status_code=502,
            content={
                "error": {"code": "upstream_error", "message": f"upstream {service} unreachable"}
            },
        )

    response_headers = {
        k: v
        for k, v in response.headers.items()
        if k.lower() not in ("content-length", "transfer-encoding", "connection")
    }
    content = response.content
    content_type = response.headers.get("content-type", "application/json")
    if "application/json" in content_type and isinstance(content, bytes) and content:
        try:
            content = content.decode("utf-8")
        except UnicodeDecodeError:
            content = response.content
    return Response(
        content=content,
        status_code=response.status_code,
        headers=response_headers,
        media_type=content_type,
    )


@app.api_route("/{prefix}/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def gateway(request: Request, prefix: str, path: str):
    service = ROUTES.get(prefix)
    if service is None:
        return JSONResponse(
            status_code=404, content={"error": {"code": "not_found", "message": "unknown route"}}
        )
    return await _proxy(request, prefix, service)


@app.get("/services", tags=["gateway"])
async def services():
    return [
        {"prefix": prefix, "service": service, "base": _upstreams().get(service)}
        for prefix, service in ROUTES.items()
    ]


@app.get("/", include_in_schema=False)
async def root():
    return {
        "service": "api-gateway",
        "status": "ok",
        "routes": list(ROUTES.keys()),
        "docs": "/docs",
    }
