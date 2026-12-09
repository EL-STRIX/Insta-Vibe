"""InstaVibe API Routes."""

from backend.app.api.routes.battle import router as battle_router
from backend.app.api.routes.health import router as health_router
from backend.app.api.routes.media import router as media_router
from backend.app.api.routes.meta import router as meta_router
from backend.app.api.routes.profiles import router as profiles_router
from backend.app.api.routes.vibes import router as vibes_router

__all__ = [
    "battle_router",
    "health_router",
    "vibes_router",
    "meta_router",
    "media_router",
    "profiles_router",
]
