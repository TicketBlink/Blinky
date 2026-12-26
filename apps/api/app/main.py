import asyncio
import hmac
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.desktop_backup_router import router as desktop_backup_router
from app.db.session import engine


DESKTOP_ALLOWED_ORIGINS = {"tauri://localhost", "http://tauri.localhost"}
DESKTOP_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        yield
    finally:
        engine.dispose()


settings = get_settings()


def validate_deployment_security(config) -> None:
    """Prevent unauthenticated non-desktop API deployments."""
    if config.environment == "production" and not config.desktop_mode:
        raise RuntimeError(
            "Production server mode is disabled until API authentication and workspace isolation are implemented. "
            "Use the protected desktop runtime or local development mode."
        )


validate_deployment_security(settings)

if settings.desktop_mode and (
    not settings.desktop_api_token or len(settings.desktop_api_token) < 32
):
    raise RuntimeError(
        "Desktop mode requires BLINKY_DESKTOP_TOKEN with at least 32 characters."
    )

app = FastAPI(
    title="Blinky API",
    description="Local-first customer-support AI simulation and evaluation API.",
    version="0.1.0",
    docs_url="/docs" if settings.environment != "production" and not settings.desktop_mode else None,
    redoc_url=None,
    openapi_url=None if settings.desktop_mode else "/openapi.json",
    lifespan=lifespan,
)


def get_desktop_allowed_origins() -> set[str]:
    origins = set(DESKTOP_ALLOWED_ORIGINS)
    if settings.desktop_mode and settings.environment == "development":
        origins.add("http://localhost:3000")
    return origins


desktop_allowed_origins = get_desktop_allowed_origins()

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(desktop_allowed_origins) if settings.desktop_mode else settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Request-ID", "X-Blinky-Desktop-Token"],
)


@app.middleware("http")
async def protect_local_api(request: Request, call_next):
    origin = request.headers.get("origin")
    fetch_site = request.headers.get("sec-fetch-site", "").lower()

    if settings.desktop_mode:
        allowed_origins = get_desktop_allowed_origins()
        if request.method == "OPTIONS":
            if origin not in allowed_origins:
                return JSONResponse(status_code=403, content={"detail": "Desktop origin is not allowed."})
            return await call_next(request)

        host = request.url.hostname
        if host not in DESKTOP_LOOPBACK_HOSTS:
            return JSONResponse(status_code=403, content={"detail": "The API only accepts loopback hosts."})
        if origin not in allowed_origins:
            return JSONResponse(status_code=403, content={"detail": "Desktop origin is not allowed."})

        supplied_token = request.headers.get("x-blinky-desktop-token", "")
        expected_token = settings.desktop_api_token or ""
        if not hmac.compare_digest(supplied_token, expected_token):
            return JSONResponse(status_code=401, content={"detail": "Desktop session authorization failed."})
        return await call_next(request)

    # The local browser launcher has no session token, so reject browser-originated
    # cross-site requests before they can reach state-changing API routes. Requests
    # from command-line tools without an Origin header remain available to the owner.
    if settings.environment != "production":
        allowed_origins = set(settings.cors_origins)
        if fetch_site == "cross-site":
            return JSONResponse(status_code=403, content={"detail": "Cross-site requests are not allowed."})
        if origin and origin not in allowed_origins:
            return JSONResponse(status_code=403, content={"detail": "Browser origin is not allowed."})

    return await call_next(request)


app.include_router(api_router, prefix="/api/v1")
app.include_router(desktop_backup_router, prefix="/api/v1")


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "blinky-api"}


@app.get("/ready", tags=["operations"])
def ready() -> dict[str, str]:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database is not ready.") from None
    return {"status": "ready", "database": "ok"}


@app.post("/desktop/shutdown", tags=["operations"])
async def desktop_shutdown(request: Request) -> dict[str, str]:
    if not settings.desktop_mode:
        raise HTTPException(status_code=404, detail="Not found.")
    server = getattr(request.app.state, "uvicorn_server", None)
    if server is None:
        raise HTTPException(status_code=503, detail="Desktop shutdown is unavailable.")
    # Let the HTTP response leave the socket before asking Uvicorn to stop.
    asyncio.get_running_loop().call_later(0.25, setattr, server, "should_exit", True)
    return {"status": "shutting_down"}
