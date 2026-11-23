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
from backend.app.providers.demo_provider import DemoProvider
from backend.app.providers.factory import DEMO_PROFILES, get_provider
from backend.app.providers.instaloader_provider import InstaloaderProvider

__all__ = [
    "DEMO_PROFILES",
    "CommentData",
    "DataSourceProvider",
    "DemoProvider",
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
