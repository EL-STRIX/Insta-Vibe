"""FastAPI dependencies for request identity, client IP, and DB sessions (API §2, TRD §4.1)."""

import hashlib
import uuid

from fastapi import Depends, Header, Request

from backend.app.core.config import Settings, get_settings
from backend.app.core.exceptions import DeviceIdRequiredException
from backend.app.db.session import get_db

__all__ = ["get_db", "get_device_id", "get_client_ip", "hash_client_ip"]


def get_device_id(
    x_device_id: str | None = Header(None, alias="X-Device-Id"),
) -> str:
    """Validate and return the required X-Device-Id UUID v4 header."""
    if not x_device_id:
        raise DeviceIdRequiredException("X-Device-Id header is required.")

    x_device_id = x_device_id.strip()
    try:
        val = uuid.UUID(x_device_id, version=4)
        return str(val)
    except (ValueError, AttributeError) as err:
        raise DeviceIdRequiredException(
            "X-Device-Id must be a valid UUID v4 format (e.g. 12345678-1234-4234-8234-123456789abc)."
        ) from err


def get_client_ip(request: Request) -> str:
    """Extract client IP address from proxy headers or connection host."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        # First IP in X-Forwarded-For is client address
        return forwarded.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()
    if request.client:
        return request.client.host
    return "127.0.0.1"


def hash_client_ip(ip: str, settings: Settings = Depends(get_settings)) -> str:
    """Compute SHA-256 hash of client IP salted with HASH_SALT (Database §8.4, Security §2)."""
    salted = f"{settings.HASH_SALT}:{ip}"
    return hashlib.sha256(salted.encode("utf-8")).hexdigest()
