"""FastAPI application factory for InstaVibe."""

import html
import logging
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_db
from backend.app.api.routes import (
    battle_router,
    health_router,
    media_router,
    meta_router,
    profiles_router,
    vibes_router,
)
from backend.app.core.config import get_settings
from backend.app.core.constants import ErrorCode
from backend.app.core.exceptions import AppException
from backend.app.core.limiter import limiter

# Configure structured logging format
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] [request_id=%(request_id)s] %(message)s"
    if "request_id" in logging.LogRecord.__dict__
    else "%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("instavibe.api")


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="InstaVibe API",
        version="2.1.0",
        docs_url="/docs" if settings.APP_ENV == "development" else None,
        redoc_url="/redoc" if settings.APP_ENV == "development" else None,
        openapi_url="/openapi.json" if settings.APP_ENV == "development" else None,
    )
    app.state.limiter = limiter

    # -------------------------------------------------------------------------
    # Middleware: Request ID and Structured Logging
    # -------------------------------------------------------------------------
    @app.middleware("http")
    async def request_id_and_logging_middleware(request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())
        request.state.request_id = request_id
        start_time = time.perf_counter()

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        response.headers["X-Request-Id"] = request_id

        # Security Headers (TRD §11, Security §4)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data: https: blob:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "script-src 'self' 'unsafe-inline'; "
            "connect-src 'self'; "
            "frame-ancestors 'none';"
        )

        if request.url.path.startswith("/static/") or request.url.path in ("/", "/index.html"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"

        logger.info(
            "%s %s %d (%.2f ms) - %s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response

    # -------------------------------------------------------------------------
    # CORS Configuration (TRD §4.1, TRD §11)
    # -------------------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.FRONTEND_ORIGIN, "http://localhost:8000", "http://127.0.0.1:8000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # -------------------------------------------------------------------------
    # Exception Handlers: Standard Error Envelopes (TRD §4.1, API §2, API §8)
    # -------------------------------------------------------------------------
    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        logger.warning(
            "RateLimitExceeded: %s (request_id=%s)",
            exc.detail,
            request_id,
        )
        response = JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            headers={"X-Request-Id": request_id, "Retry-After": "60"},
            content={
                "success": False,
                "error": {
                    "code": ErrorCode.RATE_LIMITED,
                    "message": "Per-IP request limit exceeded. Please slow down.",
                    "details": {"limit": str(exc.detail)},
                },
            },
        )
        # Inject standard rate limit headers if available
        try:
            view_rate_limit = getattr(request.state, "view_rate_limit", None)
            if view_rate_limit and hasattr(limiter, "_inject_headers"):
                response = limiter._inject_headers(response, view_rate_limit)
        except Exception:
            pass
        if "Retry-After" not in response.headers:
            response.headers["Retry-After"] = "60"
        return response

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        logger.warning(
            "AppException [%s]: %s (request_id=%s)",
            exc.code,
            exc.message,
            getattr(request.state, "request_id", "unknown"),
        )
        headers = dict(exc.headers)
        headers["X-Request-Id"] = getattr(request.state, "request_id", "")
        return JSONResponse(
            status_code=exc.status_code,
            headers=headers,
            content={
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        logger.warning("Validation error: %s (request_id=%s)", exc.errors(), request_id)
        # Check if error is on profile field
        errors = exc.errors()
        code = ErrorCode.INVALID_PARAMETER
        for err in errors:
            loc = err.get("loc", ())
            if "profile" in loc:
                code = ErrorCode.INVALID_PROFILE
                break

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            headers={"X-Request-Id": request_id},
            content={
                "success": False,
                "error": {
                    "code": code.value,
                    "message": "Validation failed for request parameters.",
                    "details": {"validation_errors": errors},
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled server error: %s (request_id=%s)", str(exc), request_id)
        # Never leak stack traces or internal paths to client (API §2, TRD §4.1)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            headers={"X-Request-Id": request_id},
            content={
                "success": False,
                "error": {
                    "code": ErrorCode.INTERNAL_ERROR.value,
                    "message": "An unexpected server error occurred.",
                    "details": {"request_id": request_id},
                },
            },
        )

    # -------------------------------------------------------------------------
    # Route Registration (API §12: Base path /api/v1 except /health)
    # -------------------------------------------------------------------------
    app.include_router(health_router)

    api_v1_router = APIRouter(prefix="/api/v1")
    api_v1_router.include_router(health_router)
    api_v1_router.include_router(vibes_router)
    api_v1_router.include_router(meta_router)
    api_v1_router.include_router(media_router)
    api_v1_router.include_router(profiles_router)
    api_v1_router.include_router(battle_router)
    app.include_router(api_v1_router)

    # Root-level aliases for utility endpoints
    app.include_router(meta_router)
    app.include_router(media_router)

    # Static file serving for Frontend (TRD §3, §10)
    root_dir = Path(__file__).resolve().parent.parent.parent
    frontend_dir = root_dir / "frontend"
    if not frontend_dir.exists():
        frontend_dir = Path("frontend").resolve()

    if frontend_dir.exists():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

        @app.get("/")
        @app.get("/index.html")
        def serve_index() -> Response:
            index_file = frontend_dir / "index.html"
            if index_file.exists():
                from fastapi.responses import FileResponse

                return FileResponse(index_file)
            return JSONResponse({"status": "ok", "app": "InstaVibe"})

        @app.get("/share/{vibe_id}", include_in_schema=False)
        def serve_share_preview(vibe_id: str, db: Session = Depends(get_db)) -> Response:
            """Serve index.html with dynamic OpenGraph meta tags for rich link previews."""
            from fastapi.responses import HTMLResponse

            from backend.app.db.models.ai import AIReport, VibeReport
            from backend.app.db.models.vibe import Vibe

            og_title = "InstaVibe — Your grid, developed"
            og_desc = "Public Instagram vibe check: radar scores, archetype, and Gen-Z roast with zero login."
            redirect_hash = "#/"

            try:
                vibe = db.scalars(select(Vibe).where(Vibe.public_id == vibe_id)).first()
                if vibe and vibe.profile:
                    username = vibe.profile.username
                    redirect_hash = f"#/?u={username}"
                    report = db.scalars(
                        select(AIReport)
                        .join(VibeReport, VibeReport.report_id == AIReport.id)
                        .where(VibeReport.vibe_id == vibe.id)
                        .order_by(desc(AIReport.version))
                    ).first()
                    if report and isinstance(report.report_data, dict):
                        rdata = report.report_data
                        arch_name = (
                            (rdata.get("archetype") or {}).get("name")
                            or (rdata.get("archetype") or {}).get("title")
                            or "Vibe Dossier"
                        )
                        score = rdata.get("vibe_score")
                        score_part = (
                            f" ({int(round(score))}/100)"
                            if isinstance(score, (int, float))
                            else ""
                        )
                        og_title = f"@{username} — {arch_name}{score_part} | InstaVibe"
                        tldr = str(rdata.get("tldr") or "").strip()
                        if tldr:
                            og_desc = tldr[:200]
                    else:
                        og_title = f"@{username} on InstaVibe"
            except Exception:
                pass

            index_file = frontend_dir / "index.html"
            if not index_file.exists():
                return JSONResponse({"status": "ok", "title": og_title})

            raw_html = index_file.read_text(encoding="utf-8")
            esc_title = html.escape(og_title, quote=True)
            esc_desc = html.escape(og_desc, quote=True)
            esc_hash = html.escape(redirect_hash, quote=True)
            og_tags = (
                f'  <meta property="og:type" content="website">\n'
                f'  <meta property="og:site_name" content="InstaVibe">\n'
                f'  <meta property="og:title" content="{esc_title}">\n'
                f'  <meta property="og:description" content="{esc_desc}">\n'
                f'  <meta name="twitter:card" content="summary">\n'
                f'  <meta name="twitter:title" content="{esc_title}">\n'
                f'  <meta name="twitter:description" content="{esc_desc}">\n'
                f'  <script>if (!window.location.hash) {{ window.location.replace("/{esc_hash}"); }}</script>\n'
            )
            injected = raw_html.replace("</head>", f"{og_tags}</head>", 1)
            return HTMLResponse(content=injected)

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        return Response(content=b"", media_type="image/x-icon", status_code=200)

    return app


app = create_app()
