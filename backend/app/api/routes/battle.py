"""Head-to-Head Vibe Battle API routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.api.deps import get_db, get_device_id
from backend.app.api.routes.vibes import create_vibe, get_vibe
from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import Depth, JobStatus, Tone
from backend.app.core.exceptions import AppException
from backend.app.core.limiter import limiter
from backend.app.core.normalization import normalize_instagram_input
from backend.app.schemas.envelope import SuccessResponse
from backend.app.schemas.vibes import CreateVibeRequest, VibeDetailResponseData
from backend.app.stats.battle import compute_vibe_battle

router = APIRouter(tags=["Battle"])


class CreateBattleRequest(BaseModel):
    profile_a: str = Field(..., min_length=1, max_length=300)
    profile_b: str = Field(..., min_length=1, max_length=300)
    depth: Depth = Depth.QUICK
    tone: Tone = Tone.MEDIUM


def _first_text(items: Any) -> str:
    if not isinstance(items, list) or not items:
        return ""
    first = items[0]
    if isinstance(first, str):
        return first
    if isinstance(first, dict):
        return str(first.get("text") or "")
    return ""


def _extract_vibe_dna(facts: dict[str, Any] | None) -> dict[str, str]:
    f = facts or {}
    gap = f.get("gap_median_days")
    if isinstance(gap, (int, float)):
        g = round(gap)
        drop_pace = (
            f"Rare eclipse (~{g}d)"
            if g >= 21
            else f"Slow burn (~{g}d)"
            if g >= 7
            else f"Steady drip (~{g}d)"
            if g >= 2
            else "Daily dropper"
        )
    else:
        drop_pace = "Irregular drops"

    cap_len = f.get("avg_caption_len") or 0
    caption_style = (
        "No-caption purist"
        if cap_len <= 5
        else "Cryptic one-liner"
        if cap_len < 30
        else "Short & punchy"
        if cap_len < 110
        else "Storyteller essays"
    )
    loc_rate = f.get("location_tag_rate") or 0
    location_vibe = (
        "Off the grid"
        if loc_rate <= 0.05
        else "Selective spots"
        if loc_rate < 0.35
        else "Geo-tagged explorer"
    )
    return {
        "drop_pace": drop_pace,
        "caption_style": caption_style,
        "location_vibe": location_vibe,
    }


def _extract_side_summary(detail: VibeDetailResponseData) -> dict[str, Any]:
    report = detail.report or {}
    archetype = report.get("archetype") or {}
    radar = report.get("radar") or {}
    facts = detail.facts or {}
    vibe_score = report.get("vibe_score")
    if vibe_score is None:
        vibe_score = facts.get("vibe_score")

    arch_title = archetype.get("name") or archetype.get("title") or "Grid Curator"
    profile_type = report.get("profile_type") or {}
    niche = str(profile_type.get("niche") or profile_type.get("nische") or "").strip()
    raw_tagline = str(archetype.get("tagline") or "").strip()
    # Prefer the profile's unique niche/alt_tagline over shared static boilerplate
    alt_tags = archetype.get("alt_taglines") or []
    if niche and niche.lower() != "feed signature":
        arch_tagline = niche
    elif isinstance(alt_tags, list) and alt_tags:
        arch_tagline = str(alt_tags[0])
    else:
        arch_tagline = raw_tagline

    return {
        "vibe_id": detail.vibe_id,
        "handle": detail.profile.username if detail.profile else "unknown",
        "full_name": detail.profile.full_name if detail.profile else None,
        "avatar_url": detail.profile.avatar_url if detail.profile else None,
        "is_verified": detail.profile.is_verified if detail.profile else False,
        "status": detail.status,
        "stage": detail.stage,
        "vibe_score": int(round(vibe_score)) if isinstance(vibe_score, (int, float)) else 50,
        "archetype": archetype.get("key") or "the_curator",
        "archetype_title": arch_title,
        "archetype_tagline": arch_tagline,
        "profile_type": profile_type.get("label") or "creator",
        "niche": niche,
        "tldr": report.get("tldr") or "",
        "roast_line": _first_text(report.get("roast_lines")),
        "green_flag": _first_text(report.get("green_flags")),
        "red_flag": _first_text(report.get("red_flags")),
        "dna": _extract_vibe_dna(facts),
        "radar": radar,
        "error": detail.error.model_dump() if detail.error else None,
    }


@router.post(
    "/battle",
    response_model=SuccessResponse[dict[str, Any]],
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("12/minute")
def create_battle(
    body: CreateBattleRequest,
    request: Request,
    response: Response,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[dict[str, Any]]:
    """Create or reuse two vibe scans and return a battle pair."""
    handle_a = normalize_instagram_input(body.profile_a)
    handle_b = normalize_instagram_input(body.profile_b)

    if handle_a == handle_b:
        raise AppException(
            code="INVALID_INPUT",
            message="Pick two different Instagram handles to start a Vibe Battle.",
            status_code=400,
        )

    res_a = create_vibe(
        CreateVibeRequest(profile=handle_a, depth=body.depth, tone=body.tone),
        request,
        response,
        device_id=device_id,
        db=db,
        settings=settings,
    )
    res_b = create_vibe(
        CreateVibeRequest(profile=handle_b, depth=body.depth, tone=body.tone),
        request,
        response,
        device_id=device_id,
        db=db,
        settings=settings,
    )

    return SuccessResponse(
        data={
            "vibe_a_id": res_a.data.vibe_id,
            "vibe_b_id": res_b.data.vibe_id,
            "profile_a": handle_a,
            "profile_b": handle_b,
            "status": "developing",
        }
    )


@router.get("/battle/{vibe_a_id}/{vibe_b_id}", response_model=SuccessResponse[dict[str, Any]])
def get_battle(
    vibe_a_id: str,
    vibe_b_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[dict[str, Any]]:
    """Poll or retrieve the completed Head-to-Head Vibe Battle comparison."""
    res_a = get_vibe(vibe_a_id, device_id=device_id, db=db, settings=settings).data
    res_b = get_vibe(vibe_b_id, device_id=device_id, db=db, settings=settings).data

    side_a = _extract_side_summary(res_a)
    side_b = _extract_side_summary(res_b)

    # Check failures first
    if res_a.status == JobStatus.FAILED.value:
        return SuccessResponse(
            data={
                "status": "failed",
                "failed_side": "a",
                "failed_handle": side_a["handle"],
                "error": side_a["error"],
                "side_a": side_a,
                "side_b": side_b,
            }
        )
    if res_b.status == JobStatus.FAILED.value:
        return SuccessResponse(
            data={
                "status": "failed",
                "failed_side": "b",
                "failed_handle": side_b["handle"],
                "error": side_b["error"],
                "side_a": side_a,
                "side_b": side_b,
            }
        )

    in_flight = (JobStatus.QUEUED.value, JobStatus.RUNNING.value)
    if (
        res_a.status in in_flight
        or res_b.status in in_flight
        or not res_a.report
        or not res_b.report
    ):
        return SuccessResponse(
            data={
                "status": "developing",
                "poll_after_ms": 1500,
                "side_a": side_a,
                "side_b": side_b,
            }
        )

    battle = compute_vibe_battle(side_a, side_b)
    return SuccessResponse(
        data={
            "status": "completed",
            "side_a": side_a,
            "side_b": side_b,
            "battle": battle,
        }
    )
