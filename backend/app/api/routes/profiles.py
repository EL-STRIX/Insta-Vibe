"""Profiles management and opt-out data deletion endpoint (API §7, Database §9, Security §5)."""

from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_db, get_device_id
from backend.app.core.config import Settings, get_settings
from backend.app.core.normalization import normalize_instagram_input
from backend.app.db.models.operational import MediaAsset
from backend.app.db.models.profile import Collection, Profile
from backend.app.db.models.vibe import Vibe
from backend.app.schemas.envelope import SuccessResponse

router = APIRouter(tags=["Profiles"])


@router.delete("/profiles/{username}/data", response_model=SuccessResponse[dict])
def opt_out_delete_profile_data(
    username: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[dict]:
    """Opt-out deletion service. Deletes stored collections, reports, vibes, and cached images across all devices."""
    clean_username = normalize_instagram_input(username)

    stmt = select(Profile).where(Profile.username == clean_username)
    profile = db.scalars(stmt).first()

    if not profile:
        return SuccessResponse(
            message="No stored data found for profile",
            data={
                "deleted": True,
                "username": clean_username,
                "collections_deleted": 0,
                "vibes_deleted": 0,
            },
        )

    # Count affected records before cascading delete
    coll_count = len(
        db.scalars(select(Collection.id).where(Collection.profile_id == profile.id)).all()
    )
    vibe_count = len(db.scalars(select(Vibe.id).where(Vibe.profile_id == profile.id)).all())

    # 1. Delete associated cached media files from disk first (Database §9)
    media_stmt = select(MediaAsset).where(MediaAsset.profile_id == profile.id)
    assets = db.scalars(media_stmt).all()
    for asset in assets:
        try:
            p = Path(asset.file_path)
            if p.exists() and p.is_file():
                p.unlink()
        except OSError:
            pass

    # 2. Delete the profile record via single SQL DELETE so DB ON DELETE CASCADE removes all linked rows cleanly
    db.execute(delete(Profile).where(Profile.id == profile.id))
    db.commit()

    return SuccessResponse(
        message="Profile data successfully purged",
        data={
            "deleted": True,
            "username": clean_username,
            "collections_deleted": coll_count,
            "vibes_deleted": vibe_count,
        },
    )
