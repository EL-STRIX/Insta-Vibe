"""Provider package exports (TRD §4.2)."""

from backend.app.core.exceptions import (
    LoginRequired,
    ProfileNotFound,
    ProfilePrivate,
    ProviderException,
    RateLimited,
    TemporaryFailure,
    Unsupported,
)
from backend.app.providers.base import (
    CommentData,
    DataSourceProvider,
    PostData,
    ProfileData,
    TaggedPostData,
)
from backend.app.providers.factory import get_provider
from backend.app.providers.instaloader_provider import InstaloaderProvider

__all__ = [
    "CommentData",
    "DataSourceProvider",
    "InstaloaderProvider",
    "LoginRequired",
    "PostData",
    "ProfileData",
    "ProfileNotFound",
    "ProfilePrivate",
    "ProviderException",
    "RateLimited",
    "TaggedPostData",
    "TemporaryFailure",
    "Unsupported",
    "get_provider",
]
