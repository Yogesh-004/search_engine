import time
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import APIRouter

from shared.core.config import get_settings


async def _run_checks(checks: dict[str, Callable[[], Awaitable[Any]]]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for name, probe in checks.items():
        started = time.perf_counter()
        try:
            ok = await probe()
            results.append(
                {
                    "name": name,
                    "status": "ok" if ok else "error",
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                }
            )
        except Exception as exc:
            results.append(
                {
                    "name": name,
                    "status": "error",
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                    "error": str(exc)[:500],
                }
            )
    return results


def build_health_router(
    service: str,
    checks: dict[str, Callable[[], Awaitable[Any]]],
    prefix: str = "",
) -> APIRouter:
    settings = get_settings()
    router = APIRouter(prefix=prefix, tags=["health"])

    @router.get("/health")
    async def health() -> dict[str, Any]:
        results = await _run_checks(checks)
        overall = "ok" if all(r["status"] == "ok" for r in results) else "degraded"
        return {
            "status": overall,
            "service": service,
            "version": settings.version,
            "environment": settings.environment,
            "checks": results,
        }

    return router
