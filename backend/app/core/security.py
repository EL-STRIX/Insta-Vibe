"""Security utilities: device ID validation, salted hashing, and IP hashing."""

import hashlib
import re
from uuid import UUID

from backend.app.core.config import get_settings
from backend.app.core.exceptions import DeviceIdRequiredException

UUID4_REGEX = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def validate_device_id(device_id: str | None) -> str:
    """Validate that the provided device_id is a valid UUID v4 format.

    Raises DeviceIdRequiredException on missing or malformed device_id.
    """
    if not device_id or not isinstance(device_id, str):
        raise DeviceIdRequiredException("X-Device-Id header is missing.")

    stripped = device_id.strip()
    if not UUID4_REGEX.match(stripped):
        raise DeviceIdRequiredException("X-Device-Id must be a valid UUID v4 string.")

    try:
        val = UUID(stripped, version=4)
        return str(val).lower()
    except ValueError:
        raise DeviceIdRequiredException("X-Device-Id must be a valid UUID v4 string.") from None


def hash_identifier(value: str, salt: str | None = None) -> str:
    """Compute SHA-256(salt + value) to avoid storing raw IPs or usernames."""
    effective_salt = salt or get_settings().HASH_SALT
    return hashlib.sha256((effective_salt + value).encode("utf-8")).hexdigest()


def hash_ip(ip: str, salt: str | None = None) -> str:
    """Compute SHA-256(HASH_SALT + ip) for rate-limiting and logging hygiene."""
    return hash_identifier(ip, salt=salt)


def hash_author(author_pk: str, salt: str | None = None) -> str:
    """Compute SHA-256(HASH_SALT + author_pk) for comment authors (no raw usernames/IDs stored)."""
    return hash_identifier(str(author_pk), salt=salt)
