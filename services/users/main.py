from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.ai.embeddings import get_embedding_provider
from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.core.security import get_current_user_id
from shared.matching.engine import build_profile_text
from shared.models import UserPreference, UserProfile
from shared.schemas import PreferencesOut, PreferencesUpdate, ProfileOut, ProfileUpdate

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(title="users-service", version=settings.version, lifespan=lifespan)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


async def _get_or_create_profile(session: AsyncSession, user_id: int) -> UserProfile:
    profile = (
        await session.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile is None:
        profile = UserProfile(user_id=user_id)
        session.add(profile)
        await session.commit()
    return profile


async def _get_or_create_preferences(session: AsyncSession, user_id: int) -> UserPreference:
    pref = (
        await session.execute(select(UserPreference).where(UserPreference.user_id == user_id))
    ).scalar_one_or_none()
    if pref is None:
        pref = UserPreference(user_id=user_id)
        session.add(pref)
        await session.commit()
    return pref


@app.get("/users/me/profile", response_model=ProfileOut, tags=["users"])
async def get_profile(
    user_id: int = Depends(get_current_user_id), session: AsyncSession = Depends(get_session)
):
    profile = await _get_or_create_profile(session, user_id)
    return ProfileOut.model_validate(profile)


@app.patch("/users/me/profile", response_model=ProfileOut, tags=["users"])
async def update_profile(
    body: ProfileUpdate,
    user_id: int = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
):
    profile = await _get_or_create_profile(session, user_id)
    updates = body.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(profile, key, value)
    text = await build_profile_text(profile)
    if text.strip():
        try:
            provider = get_embedding_provider()
            profile.embedding = await provider.embed_one(text)
        except Exception as exc:
            logger.warning(
                "profile embedding failed", extra={"user_id": user_id, "error": str(exc)}
            )
    await session.commit()
    return ProfileOut.model_validate(profile)


@app.get("/users/me/preferences", response_model=PreferencesOut, tags=["users"])
async def get_preferences(
    user_id: int = Depends(get_current_user_id), session: AsyncSession = Depends(get_session)
):
    pref = await _get_or_create_preferences(session, user_id)
    return PreferencesOut.model_validate(pref)


@app.put("/users/me/preferences", response_model=PreferencesOut, tags=["users"])
async def update_preferences(
    body: PreferencesUpdate,
    user_id: int = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_session),
):
    pref = await _get_or_create_preferences(session, user_id)
    updates = body.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(pref, key, value)
    await session.commit()
    return PreferencesOut.model_validate(pref)


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "users", "status": "ok"}
