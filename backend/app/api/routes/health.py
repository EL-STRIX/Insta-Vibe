"""Health endpoints for API and Worker processes (API §7, TRD §4.1)."""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from backend.app.core.config import get_settings

logger = logging.getLogger("instavibe.health")
router = APIRouter(tags=["health"])


@router.get("/health", status_code=status.HTTP_200_OK)
async def health_check() -> dict:
    """Process and basic configuration check. Returns 200 OK when operational."""
    settings = get_settings()
    # In Phase 1 without active MySQL connection established yet, check basic process state
    return {
        "success": True,
        "message": "OK",
        "data": {
            "status": "healthy",
            "app": "InstaVibe",
            "environment": settings.APP_ENV,
            "demo_mode": settings.DEMO_MODE,
            "timestamp": datetime.now(UTC).isoformat(),
        },
    }


@router.get("/health/worker", status_code=status.HTTP_200_OK)
async def worker_health_check() -> JSONResponse:
    """Worker health check endpoint returning last heartbeat age and cooldown state."""
    # Stub for Phase 1; wired to system_state in Phase 4
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "success": True,
            "message": "OK",
            "data": {
                "worker_status": "standby",
                "last_heartbeat_age_seconds": 0,
                "cooldown_active": False,
                "cooldown_until": None,
            },
        },
    )
