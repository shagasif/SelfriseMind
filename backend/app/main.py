from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth_router
from app.api.v1.conversations import router as conversations_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.materials import router as materials_router
from app.api.v1.profile import router as profile_router
from app.api.v1.subjects import router as subjects_router
from app.api.v1.workspaces import router as workspaces_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.db.seed import seed_featured_subjects
from app.db.session import AsyncSessionLocal, check_db_connection, engine


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Manage startup and shutdown resources."""
    async with AsyncSessionLocal() as session:
        await seed_featured_subjects(session)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="SelfriseMind backend API ($0 personal learning prototype)",
    lifespan=lifespan,
)

register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next) -> Response:
    """Attach a unique X-Request-ID header to every request and response."""
    request_id = request.headers.get("X-Request-ID") or f"req_{uuid4().hex[:12]}"
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(auth_router, prefix="/api/v1")
app.include_router(profile_router, prefix="/api/v1")
app.include_router(subjects_router, prefix="/api/v1")
app.include_router(workspaces_router, prefix="/api/v1")
app.include_router(materials_router, prefix="/api/v1")
app.include_router(conversations_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    """Basic root endpoint confirming the API is running."""
    return {
        "message": "SelfriseMind API is running",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["system"])
@app.get("/api/v1/health", tags=["system"])
async def health_check() -> dict[str, str]:
    """Health-check endpoint for local verification and hosting probes."""
    return {
        "status": "ok",
        "service": "selfrisemind-backend",
        "version": "0.1.0",
        "environment": settings.app_env,
    }


@app.get("/health/db", tags=["system"])
@app.get("/api/v1/health/db", tags=["system"])
async def database_health_check() -> dict[str, str]:
    """Verify live connectivity to the PostgreSQL database."""
    try:
        await check_db_connection()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection failed",
        ) from exc

    return {
        "status": "ok",
        "database": "connected",
    }
