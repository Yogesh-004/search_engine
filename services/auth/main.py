from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from shared.core.config import get_settings
from shared.core.db import get_session, init_db, ping_db
from shared.core.errors import ConflictError, UnauthorizedError, install_handlers
from shared.core.health import build_health_router
from shared.core.logging import setup_logging, silence_noisy_loggers
from shared.core.redis import ping_redis
from shared.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user_id,
    hash_password,
    verify_password,
)
from shared.models import User, UserPreference, UserProfile
from shared.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)

settings = get_settings()
logger = setup_logging(settings.service_name, settings.log_level, settings.loki_url)
silence_noisy_loggers()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.auto_create_tables:
        await init_db()
    yield


app = FastAPI(
    title="auth-service",
    version=settings.version,
    lifespan=lifespan,
    root_path="",
)
install_handlers(app)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
app.include_router(build_health_router(settings.service_name, {"db": ping_db, "redis": ping_redis}))


async def _issue_tokens(user: User) -> TokenResponse:
    access = create_access_token(user.id, {"email": user.email})
    refresh = create_refresh_token(user.id, {"email": user.email})
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        user=UserOut.model_validate(user),
    )


@app.post("/auth/register", response_model=TokenResponse, tags=["auth"])
async def register(body: RegisterRequest, session: AsyncSession = Depends(get_session)):
    existing = (
        await session.execute(select(User).where(User.email == body.email.lower()))
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("email already registered")
    user = User(
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        full_name=body.full_name,
    )
    session.add(user)
    await session.flush()
    session.add(UserProfile(user_id=user.id))
    session.add(UserPreference(user_id=user.id))
    await session.commit()
    logger.info("user registered", extra={"user_id": user.id, "email": user.email})
    return await _issue_tokens(user)


@app.post("/auth/login", response_model=TokenResponse, tags=["auth"])
async def login(body: LoginRequest, session: AsyncSession = Depends(get_session)):
    user = (
        await session.execute(select(User).where(User.email == body.email.lower()))
    ).scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise UnauthorizedError("invalid credentials")
    if not user.is_active:
        raise UnauthorizedError("account disabled")
    logger.info("user logged in", extra={"user_id": user.id})
    return await _issue_tokens(user)


@app.post("/auth/refresh", response_model=TokenResponse, tags=["auth"])
async def refresh(body: RefreshRequest, session: AsyncSession = Depends(get_session)):
    payload = decode_token(body.refresh_token, expected_type="refresh")
    user = await session.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise UnauthorizedError("invalid refresh token")
    return await _issue_tokens(user)


@app.get("/auth/me", response_model=UserOut, tags=["auth"])
async def me(
    user_id: int = Depends(get_current_user_id), session: AsyncSession = Depends(get_session)
):
    user = await session.get(User, user_id)
    if user is None:
        raise UnauthorizedError("user not found")
    return UserOut.model_validate(user)


@app.get("/", include_in_schema=False)
async def root():
    return {"service": "auth", "status": "ok"}
