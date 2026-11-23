"""InstaVibe typed exception hierarchy and standard error envelope mappings."""

from typing import Any

from backend.app.core.constants import ErrorCode


class AppException(Exception):
    """Base exception for all application errors mapped to HTTP error envelope."""

    def __init__(
        self,
        code: ErrorCode | str,
        message: str,
        status_code: int = 400,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.code = code if isinstance(code, str) else code.value
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        self.headers = headers or {}


class DeviceIdRequiredException(AppException):
    def __init__(
        self, message: str = "X-Device-Id header is required and must be a valid UUID v4."
    ):
        super().__init__(
            code=ErrorCode.DEVICE_ID_REQUIRED,
            message=message,
            status_code=400,
        )


class NotFoundException(AppException):
    def __init__(self, message: str = "Requested resource was not found."):
        super().__init__(
            code=ErrorCode.NOT_FOUND,
            message=message,
            status_code=404,
        )


class ModuleUnknownException(AppException):
    def __init__(self, module_key: str):
        super().__init__(
            code=ErrorCode.MODULE_UNKNOWN,
            message=f"Module '{module_key}' is not in the registry.",
            status_code=404,
            details={"module_key": module_key},
        )


class VibeNotReadyException(AppException):
    def __init__(self, message: str = "The requested vibe data or analysis is not ready yet."):
        super().__init__(
            code=ErrorCode.VIBE_NOT_READY,
            message=message,
            status_code=409,
        )


class InvalidProfileException(AppException):
    def __init__(self, message: str = "That is not a valid Instagram username or URL."):
        super().__init__(
            code=ErrorCode.INVALID_PROFILE,
            message=message,
            status_code=422,
        )


class InvalidParameterException(AppException):
    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(
            code=ErrorCode.INVALID_PARAMETER,
            message=message,
            status_code=422,
            details=details,
        )


class GlowupMismatchException(AppException):
    def __init__(
        self,
        message: str = "Glow-up comparisons require two vibes for the same profile on this device.",
    ):
        super().__init__(
            code=ErrorCode.GLOWUP_MISMATCH,
            message=message,
            status_code=422,
        )


class RateLimitedException(AppException):
    def __init__(self, retry_after: int, message: str = "Too many requests. Please slow down."):
        super().__init__(
            code=ErrorCode.RATE_LIMITED,
            message=message,
            status_code=429,
            details={"retry_after": retry_after},
            headers={"Retry-After": str(retry_after)},
        )


class DailyLimitReachedException(AppException):
    def __init__(
        self,
        scope: str,
        resets_at: str,
        message: str = "Daily limit reached for today.",
    ):
        super().__init__(
            code=ErrorCode.DAILY_LIMIT_REACHED,
            message=message,
            status_code=429,
            details={"scope": scope, "resets_at": resets_at},
        )


class CooldownActiveException(AppException):
    def __init__(
        self,
        cooldown_until: str,
        alternatives: list[str] | None = None,
        message: str = "Instagram collector is currently in cooldown.",
    ):
        super().__init__(
            code=ErrorCode.COOLDOWN_ACTIVE,
            message=message,
            status_code=503,
            details={
                "cooldown_until": cooldown_until,
                "alternatives": alternatives or ["cached", "demo"],
            },
        )


class AIUnavailableException(AppException):
    def __init__(self, message: str = "AI analysis service is currently unavailable."):
        super().__init__(
            code=ErrorCode.AI_UNAVAILABLE,
            message=message,
            status_code=503,
        )


class MediaForbiddenHostException(AppException):
    def __init__(self, host: str):
        super().__init__(
            code=ErrorCode.MEDIA_FORBIDDEN_HOST,
            message=f"Media host '{host}' is not in the allowed Instagram CDN domain list.",
            status_code=422,
            details={"host": host},
        )


class MediaTooLargeException(AppException):
    def __init__(self, size: int, max_bytes: int):
        super().__init__(
            code=ErrorCode.MEDIA_TOO_LARGE,
            message=f"Media size of {size} bytes exceeds the maximum limit of {max_bytes} bytes.",
            status_code=422,
            details={"size": size, "max_bytes": max_bytes},
        )


# =========================================================================
# Provider Typed Exceptions (TRD §4.2)
# Core code catches these typed exceptions; core never imports Instaloader.
# =========================================================================


class ProviderException(Exception):
    """Base exception for data source provider errors."""


class ProfileNotFound(ProviderException):
    """Instagram profile was not found (404)."""


class ProfilePrivate(ProviderException):
    """Instagram profile is private and cannot be scraped."""


class RateLimited(ProviderException):
    """Instagram returned HTTP 429 or excessive request challenge."""


class LoginRequired(ProviderException):
    """Instagram redirected to login wall or checkpoint."""


class TemporaryFailure(ProviderException):
    """Network, timeout, or transient error while scraping."""


class Unsupported(ProviderException):
    """Requested module or feature is not supported by the active provider."""
