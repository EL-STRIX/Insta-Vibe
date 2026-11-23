"""Public meta endpoint providing client discovery and limits (API §7)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.api.deps import get_db
from backend.app.core.config import Settings, get_settings
from backend.app.db.repositories.counter_repository import CounterRepository
from backend.app.providers.demo_provider import get_demo_profiles
from backend.app.schemas.envelope import SuccessResponse
from backend.app.schemas.meta import MetaResponseData

router = APIRouter(tags=["Meta"])


@router.get("/meta", response_model=SuccessResponse[MetaResponseData])
def get_meta(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[MetaResponseData]:
    """Public discovery endpoint returning operational flags, limits, and demo profiles."""
    counter_repo = CounterRepository(db, settings)
    is_cooling, cooldown_until = counter_repo.get_cooldown_status()

    limits = {
        "daily_scans_per_device": settings.DAILY_SCANS_PER_DEVICE,
        "daily_scans_per_ip": settings.DAILY_SCANS_PER_IP,
        "daily_reviews_per_device": settings.DAILY_REVIEWS_PER_DEVICE,
        "daily_reviews_per_ip": settings.DAILY_REVIEWS_PER_IP,
        "quick_max_posts": settings.QUICK_MAX_POSTS,
        "full_max_posts": settings.FULL_MAX_POSTS,
        "media_max_bytes": settings.MEDIA_MAX_BYTES,
    }

    demo_usernames = get_demo_profiles()

    data = MetaResponseData(
        demo_mode=settings.DEMO_MODE or settings.DATA_PROVIDER == "demo",
        tones=["wholesome", "medium", "unhinged"],
        depths=["quick", "full"],
        limits=limits,
        cooldown_until=cooldown_until,
        demo_profiles=demo_usernames,
        schema_version=2,
        app_version="2.1.0",
    )
    return SuccessResponse(data=data)
