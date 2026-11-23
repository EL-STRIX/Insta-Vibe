"""InstaVibe shared constants and value sets.

The ten documents in /docs are the single source of truth.
These exact strings must be used everywhere across the backend and frontend.
"""

from enum import StrEnum


class Tone(StrEnum):
    WHOLESOME = "wholesome"
    MEDIUM = "medium"
    UNHINGED = "unhinged"


class Depth(StrEnum):
    QUICK = "quick"
    FULL = "full"


class Mode(StrEnum):
    STANDARD = "standard"  # Quick scan internal mode
    DEEP = "deep"  # Full scan internal mode
    CUSTOM = "custom"  # Later scan mode


# Mapping between API depth and internal mode
DEPTH_TO_MODE: dict[Depth, Mode] = {
    Depth.QUICK: Mode.STANDARD,
    Depth.FULL: Mode.DEEP,
}

MODE_TO_DEPTH: dict[Mode, Depth] = {
    Mode.STANDARD: Depth.QUICK,
    Mode.DEEP: Depth.FULL,
}


class ModuleStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    SAMPLED = "sampled"
    PARTIAL = "partial"
    RESTRICTED = "restricted"
    UNSUPPORTED = "unsupported"
    FAILED = "failed"
    SKIPPED = "skipped"


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"


class ReportState(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FALLBACK = "fallback"
    FAILED = "failed"


class ReviewState(StrEnum):
    NONE = "none"
    PENDING = "pending"
    READY = "ready"
    FALLBACK = "fallback"
    FAILED = "failed"


class StageKey(StrEnum):
    RESOLVE_PROFILE = "resolve_profile"
    COLLECT_POSTS = "collect_posts"
    COLLECT_COMMENTS = "collect_comments"
    COLLECT_TAGGED = "collect_tagged"
    DERIVE = "derive"
    STATISTICS = "statistics"
    AI_ANALYSIS = "ai_analysis"


class JobType(StrEnum):
    COLLECTION = "collection"
    AI_ANALYSIS = "ai_analysis"
    AI_REVIEW = "ai_review"
    PURGE = "purge"


class AnalysisStageKind(StrEnum):
    BATCH = "batch"
    ANALYSIS = "analysis"
    SYNTHESIS = "synthesis"
    REVIEW = "review"


class CounterKind(StrEnum):
    SCAN = "scan"
    REVIEW = "review"


class CounterScope(StrEnum):
    DEVICE = "device"
    IP = "ip"


class ModuleClass(StrEnum):
    DIRECT = "direct"
    CONDITIONAL = "conditional"
    DERIVED = "derived"
    LIMITED = "limited"
    UNSUPPORTED = "unsupported"


class ErrorCode(StrEnum):
    # Synchronous HTTP Error Codes (API §8)
    DEVICE_ID_REQUIRED = "DEVICE_ID_REQUIRED"
    NOT_FOUND = "NOT_FOUND"
    MODULE_UNKNOWN = "MODULE_UNKNOWN"
    VIBE_NOT_READY = "VIBE_NOT_READY"
    INVALID_PROFILE = "INVALID_PROFILE"
    INVALID_PARAMETER = "INVALID_PARAMETER"
    GLOWUP_MISMATCH = "GLOWUP_MISMATCH"
    RATE_LIMITED = "RATE_LIMITED"
    DAILY_LIMIT_REACHED = "DAILY_LIMIT_REACHED"
    COOLDOWN_ACTIVE = "COOLDOWN_ACTIVE"
    AI_UNAVAILABLE = "AI_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    MEDIA_FORBIDDEN_HOST = "MEDIA_FORBIDDEN_HOST"
    MEDIA_TOO_LARGE = "MEDIA_TOO_LARGE"

    # Asynchronous Vibe / Pipeline Error Codes (API §8)
    PROFILE_NOT_FOUND = "PROFILE_NOT_FOUND"
    PROFILE_PRIVATE = "PROFILE_PRIVATE"
    NO_DATA = "NO_DATA"
    COLLECTION_FAILED = "COLLECTION_FAILED"
