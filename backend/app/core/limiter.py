"""Rate limiting utilities and slowapi configuration (TRD §4.1, TRD §11, Security §2)."""

from fastapi import Request
from slowapi import Limiter

from backend.app.api.deps import get_client_ip
from backend.app.core.security import hash_ip


def get_hashed_client_ip(request: Request) -> str:
    """Extract client IP and return salted SHA-256 hash for privacy-safe rate limiting key."""
    raw_ip = get_client_ip(request)
    return hash_ip(raw_ip)


# Central limiter instance keyed on salted hashed IP
limiter = Limiter(
    key_func=get_hashed_client_ip,
    default_limits=["60/minute"],
)
