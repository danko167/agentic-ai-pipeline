import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from sqlalchemy import inspect, text
from app.core.logging import request_id_ctx, setup_logging
from app.core.config import settings
from app.db.base import Base
from app.db.session import SessionLocal, engine

# IMPORTANT: ensure models are imported so tables are registered
import app.db.models  # noqa: F401

from app.api.routes.webhooks_m365 import router as m365_webhook_router
from app.api.routes.integrations_m365 import router as m365_integrations_router
from app.api.routes.emails import router as emails_router
from app.api.routes.intents import router as intents_router
from app.api.routes.settings import router as settings_router
from app.api.routes.stats import router as stats_router

from fastapi.middleware.cors import CORSMiddleware


def create_app() -> FastAPI:
    setup_logging()
    Base.metadata.create_all(bind=engine)

    _ensure_llm_extraction_token_columns()
    _ensure_m365_mailbox_export_format_column()

    app = FastAPI(title=settings.APP_TITLE, version=settings.APP_VERSION)
    app.include_router(m365_webhook_router)
    app.include_router(m365_integrations_router)
    app.include_router(emails_router)
    app.include_router(intents_router)
    app.include_router(settings_router)
    app.include_router(stats_router)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.CORS_ORIGINS),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    log = logging.getLogger("api")

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        token = request_id_ctx.set(request_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)

        duration_ms = (time.perf_counter() - start) * 1000
        log.info(
            "request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round(duration_ms, 2),
                "client_ip": request.client.host if request.client else None,
                "user_agent": request.headers.get("user-agent"),
            },
        )

        response.headers.setdefault("X-Request-Id", request_id)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), interest-cohort=()",
        )
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-site")

        return response

    @app.get("/health")
    def health():
        return {"status": "ok", "version": settings.APP_VERSION}

    @app.get("/ready")
    def ready():
        try:
            db = SessionLocal()
            db.execute(text("SELECT 1"))
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Database unavailable") from exc
        finally:
            try:
                db.close()
            except Exception:
                pass

        return {"status": "ready"}

    return app


def _ensure_llm_extraction_token_columns() -> None:
    inspector = inspect(engine)
    try:
        columns = {col["name"] for col in inspector.get_columns("llm_extractions")}
    except Exception:
        return

    missing = [
        name
        for name in ("prompt_tokens", "completion_tokens", "total_tokens")
        if name not in columns
    ]

    if not missing:
        return

    column_types = {
        "prompt_tokens": "INTEGER NOT NULL DEFAULT 0",
        "completion_tokens": "INTEGER NOT NULL DEFAULT 0",
        "total_tokens": "INTEGER NOT NULL DEFAULT 0",
    }

    with engine.begin() as conn:
        for name in missing:
            conn.execute(
                text(
                    f"ALTER TABLE llm_extractions ADD COLUMN {name} {column_types[name]}"
                )
            )


def _ensure_m365_mailbox_export_format_column() -> None:
    inspector = inspect(engine)
    try:
        columns = {col["name"] for col in inspector.get_columns("m365_mailboxes")}
    except Exception:
        return

    if "export_format" in columns:
        return

    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE m365_mailboxes ADD COLUMN export_format VARCHAR(10) NOT NULL DEFAULT 'csv'"
            )
        )

app = create_app()
