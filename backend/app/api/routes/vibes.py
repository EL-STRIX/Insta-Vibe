"""Core Vibe, Scan, Report, Review, and Detail routes (API §4 - §6)."""

import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import and_, desc, select
from sqlalchemy.orm import Session

from backend.app.api.deps import get_client_ip, get_db, get_device_id, hash_client_ip
from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import (
    DEPTH_TO_MODE,
    AnalysisStageKind,
    JobStatus,
    JobType,
    Mode,
    ModuleClass,
    ModuleStatus,
    ReportState,
    ReviewState,
    StageKey,
)
from backend.app.core.exceptions import (
    GlowupMismatchException,
    ModuleUnknownException,
    NotFoundException,
    VibeNotReadyException,
)
from backend.app.core.limiter import limiter
from backend.app.core.normalization import normalize_instagram_input
from backend.app.db.models.ai import AIReport, VibeReport
from backend.app.db.models.content import Post
from backend.app.db.models.job import Job
from backend.app.db.models.module_result import ModuleResult
from backend.app.db.models.profile import ProfileSnapshot
from backend.app.db.models.statistics import Statistic
from backend.app.db.models.vibe import Vibe
from backend.app.db.repositories.ai_repository import ReportRepository, StageRepository
from backend.app.db.repositories.collection_repository import (
    CollectionRepository,
    ProfileRepository,
)
from backend.app.db.repositories.counter_repository import CounterRepository
from backend.app.db.repositories.job_repository import JobRepository
from backend.app.db.repositories.vibe_repository import VibeRepository
from backend.app.pipeline.registry import MODULE_NAMES, MODULE_REGISTRY
from backend.app.schemas.envelope import SuccessResponse
from backend.app.schemas.modules import ModuleDetailResponse, ModuleItemResponse, SamplingInfo
from backend.app.schemas.reports import CreateReportRequest, ReportVersionSummary
from backend.app.schemas.reviews import ReviewResponseData
from backend.app.schemas.vibes import (
    CreateVibeRequest,
    CreateVibeResponseData,
    GlowupAxisDelta,
    GlowupResponseData,
    VibeCollectionData,
    VibeCoverageSummary,
    VibeDetailResponseData,
    VibeErrorData,
    VibeHistoryItem,
    VibeHistoryResponseData,
    VibeProfileData,
    VibeStageData,
)
from backend.app.stats.receipts import select_receipt_posts

router = APIRouter(tags=["Vibes"])


# =============================================================================
# Helper: Build stages list for Vibe
# =============================================================================
def build_vibe_stages(vibe: Vibe, db: Session) -> list[VibeStageData]:
    """Build the stages array for GET /vibes/{id} according to current pipeline stage."""
    stages_order = [
        StageKey.RESOLVE_PROFILE.value,
        StageKey.COLLECT_POSTS.value,
        StageKey.COLLECT_COMMENTS.value,
        StageKey.COLLECT_TAGGED.value,
        StageKey.DERIVE.value,
        StageKey.STATISTICS.value,
        StageKey.AI_ANALYSIS.value,
    ]

    current_stage = vibe.stage or StageKey.RESOLVE_PROFILE.value
    stages: list[VibeStageData] = []

    if vibe.status in (JobStatus.COMPLETED.value, JobStatus.PARTIAL.value):
        # All completed
        for k in stages_order:
            stages.append(VibeStageData(key=k, status=ModuleStatus.COMPLETED.value))
    elif vibe.status == JobStatus.FAILED.value:
        # Up to failure stage
        found_current = False
        for k in stages_order:
            if not found_current:
                if k == current_stage:
                    stages.append(VibeStageData(key=k, status=ModuleStatus.FAILED.value))
                    found_current = True
                else:
                    stages.append(VibeStageData(key=k, status=ModuleStatus.COMPLETED.value))
            else:
                stages.append(VibeStageData(key=k, status=ModuleStatus.SKIPPED.value))
    else:
        # Running or queued
        try:
            curr_idx = stages_order.index(current_stage)
        except ValueError:
            curr_idx = 0

        for i, k in enumerate(stages_order):
            if i < curr_idx:
                stages.append(VibeStageData(key=k, status=ModuleStatus.COMPLETED.value))
            elif i == curr_idx:
                st = (
                    ModuleStatus.RUNNING.value
                    if vibe.status == JobStatus.RUNNING.value
                    else ModuleStatus.PENDING.value
                )
                stages.append(VibeStageData(key=k, status=st))
            else:
                stages.append(VibeStageData(key=k, status=ModuleStatus.PENDING.value))

    return stages


# =============================================================================
# 4.1 Create a Vibe (POST /vibes & alias POST /scans)
# =============================================================================
@router.post(
    "/vibes",
    response_model=SuccessResponse[CreateVibeResponseData],
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("20/minute")
@router.post(
    "/scans",
    response_model=SuccessResponse[CreateVibeResponseData],
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("20/minute")
def create_vibe(
    body: CreateVibeRequest,
    request: Request,
    response: Response,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[CreateVibeResponseData]:
    """Create a new vibe scan request (API §4.1)."""
    # 1. Normalize profile input format only (no network call)
    clean_username = normalize_instagram_input(body.profile)

    # 2. Check daily scan caps (per device and per hashed IP)
    client_ip = get_client_ip(request)
    ip_hash = hash_client_ip(client_ip, settings)
    counter_repo = CounterRepository(db, settings)
    counter_repo.check_scan_caps(device_id, ip_hash)

    profile_repo = ProfileRepository(db)
    coll_repo = CollectionRepository(db)
    vibe_repo = VibeRepository(db)
    job_repo = JobRepository(db)
    report_repo = ReportRepository(db)

    profile = profile_repo.get_by_username(clean_username)
    internal_mode = DEPTH_TO_MODE.get(body.depth, Mode.STANDARD)

    if profile:
        # 3. In-flight duplicate: same device + username + depth already queued or running
        inflight = vibe_repo.find_inflight(device_id, profile.id, body.depth.value)
        if inflight:
            response.status_code = status.HTTP_200_OK
            return SuccessResponse(
                message="Scan already in progress",
                data=CreateVibeResponseData(
                    vibe_id=inflight.public_id,
                    status=inflight.status,
                    cached=False,
                    existing=True,
                    tone_requested=inflight.tone_requested,
                    tone_applied=inflight.tone_applied,
                    poll_after_ms=1500,
                ),
            )

        # 4. Cache hit: completed collection for same username and depth within CACHE_TTL_HOURS
        cached_coll = coll_repo.find_recent_completed(
            profile.id, internal_mode.value, max_age_hours=settings.CACHE_TTL_HOURS
        )
        if cached_coll:
            # Check if a report exists for this tone
            cached_report = report_repo.find_cached(cached_coll.id, body.tone.value)
            vibe_public_id = str(uuid.uuid4())

            if cached_report:
                vibe = vibe_repo.create_vibe(
                    public_id=vibe_public_id,
                    device_id=device_id,
                    profile_id=profile.id,
                    collection_id=cached_coll.id,
                    depth=body.depth.value,
                    tone_requested=body.tone.value,
                    tone_applied=cached_report.tone,
                    from_cache=True,
                    status=JobStatus.COMPLETED.value,
                    report_state=cached_report.state,
                )
                vibe.stage = StageKey.AI_ANALYSIS.value
                # Link vibe report
                link = VibeReport(vibe_id=vibe.id, report_id=cached_report.id)
                db.add(link)
                db.commit()

                response.status_code = status.HTTP_200_OK
                return SuccessResponse(
                    message="Scan loaded from cache",
                    data=CreateVibeResponseData(
                        vibe_id=vibe.public_id,
                        status=vibe.status,
                        cached=True,
                        existing=False,
                        tone_requested=vibe.tone_requested,
                        tone_applied=vibe.tone_applied,
                        poll_after_ms=None,
                    ),
                )
            else:
                # Cache has data, but needs AI report for this tone
                vibe = vibe_repo.create_vibe(
                    public_id=vibe_public_id,
                    device_id=device_id,
                    profile_id=profile.id,
                    collection_id=cached_coll.id,
                    depth=body.depth.value,
                    tone_requested=body.tone.value,
                    tone_applied=body.tone.value,
                    from_cache=True,
                    status=JobStatus.QUEUED.value,
                    report_state=ReportState.PENDING.value,
                )
                vibe.stage = StageKey.AI_ANALYSIS.value
                job_repo.create_job(
                    job_type=JobType.AI_ANALYSIS.value,
                    collection_id=cached_coll.id,
                    vibe_id=vibe.id,
                    payload={"tone": body.tone.value, "depth": body.depth.value},
                )
                db.commit()

                response.status_code = status.HTTP_200_OK
                return SuccessResponse(
                    message="Scan data loaded from cache; analyzing report",
                    data=CreateVibeResponseData(
                        vibe_id=vibe.public_id,
                        status=vibe.status,
                        cached=True,
                        existing=False,
                        tone_requested=vibe.tone_requested,
                        tone_applied=vibe.tone_applied,
                        poll_after_ms=1500,
                    ),
                )

    # 5. Cooldown check: if collector is cooling down and no cache exists -> 503 COOLDOWN_ACTIVE
    is_cooling, cooldown_until = counter_repo.get_cooldown_status()
    if is_cooling and cooldown_until:
        from backend.app.core.exceptions import CooldownActiveException

        raise CooldownActiveException(cooldown_until=cooldown_until)

    # 6. Otherwise create new live collection job
    if not profile:
        profile = profile_repo.create_or_get(clean_username)

    provider_name = "instaloader"
    coll = coll_repo.create_collection(
        profile_id=profile.id,
        mode=internal_mode.value,
        provider=provider_name,
        retention_days=settings.RETENTION_DAYS,
    )

    vibe_public_id = str(uuid.uuid4())
    vibe = vibe_repo.create_vibe(
        public_id=vibe_public_id,
        device_id=device_id,
        profile_id=profile.id,
        collection_id=coll.id,
        depth=body.depth.value,
        tone_requested=body.tone.value,
        tone_applied=body.tone.value,
        from_cache=False,
        status=JobStatus.QUEUED.value,
        report_state=ReportState.PENDING.value,
    )
    vibe.stage = StageKey.RESOLVE_PROFILE.value

    # Queue background collection job
    job_repo.create_job(
        job_type=JobType.COLLECTION.value,
        vibe_id=vibe.id,
        collection_id=coll.id,
        payload={"tone": body.tone.value, "depth": body.depth.value},
    )

    # Record scan consumed
    counter_repo.record_scan_consumed(device_id, ip_hash)
    db.commit()

    return SuccessResponse(
        message="Scan started",
        data=CreateVibeResponseData(
            vibe_id=vibe.public_id,
            status=vibe.status,
            cached=False,
            existing=False,
            tone_requested=vibe.tone_requested,
            tone_applied=vibe.tone_applied,
            poll_after_ms=1500,
        ),
    )


# =============================================================================
# 4.2 Get a Vibe (GET /vibes/{vibe_id})
# =============================================================================
@router.get("/vibes/{vibe_id}", response_model=SuccessResponse[VibeDetailResponseData])
def get_vibe(
    vibe_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[VibeDetailResponseData]:
    """Main polling endpoint for vibe status and report (API §4.2)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)

    # Ownership check: unknown or owned by another device returns 404 NOT_FOUND (never 403)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    # Profile info
    profile_data: VibeProfileData | None = None
    if vibe.profile:
        snap = None
        if vibe.collection_id:
            snap_stmt = select(ProfileSnapshot).where(
                ProfileSnapshot.collection_id == vibe.collection_id
            )
            snap = db.scalars(snap_stmt).first()

        avatar = None
        if snap and snap.avatar_source_url:
            avatar = f"/api/v1/media/proxy?u={quote(snap.avatar_source_url, safe='')}"

        profile_data = VibeProfileData(
            username=vibe.profile.username,
            full_name=snap.full_name if snap else None,
            avatar_url=avatar,
            is_verified=snap.is_verified if snap else False,
        )

    # Collection info
    collection_data: VibeCollectionData | None = None
    coverage = VibeCoverageSummary()
    if vibe.collection:
        coll = vibe.collection
        collected_dt = coll.completed_at or coll.created_at
        age_hours = None
        if collected_dt:
            age_hours = round(
                (datetime.now(UTC) - collected_dt.replace(tzinfo=UTC)).total_seconds() / 3600.0,
                1,
            )
        post_count = len(db.scalars(select(Post.id).where(Post.collection_id == coll.id)).all())

        coll_provider = coll.provider or "instaloader"

        collection_data = VibeCollectionData(
            collected_at=collected_dt.isoformat() if collected_dt else None,
            age_hours=age_hours,
            from_cache=vibe.from_cache,
            posts_collected=post_count,
            provider=coll_provider,
        )

        # Coverage summary
        mod_results = db.scalars(
            select(ModuleResult).where(ModuleResult.collection_id == coll.id)
        ).all()
        for mr in mod_results:
            st = mr.status
            if hasattr(coverage, st):
                setattr(coverage, st, getattr(coverage, st) + 1)
    else:
        # Before collection exists
        coll_provider = "instaloader"
        collection_data = VibeCollectionData(
            collected_at=None,
            age_hours=None,
            from_cache=vibe.from_cache,
            posts_collected=0,
            provider=coll_provider,
        )

    # Report object (if ready or fallback)
    report_dict: dict[str, Any] | None = None
    facts_dict: dict[str, Any] = {}
    if vibe.report_state in (ReportState.READY.value, ReportState.FALLBACK.value):
        target_tone = vibe.tone_applied or vibe.tone_requested
        report_row = None

        # 1. Prefer report matching the currently selected tone on this vibe
        if target_tone:
            tone_stmt = (
                select(AIReport)
                .join(VibeReport, VibeReport.report_id == AIReport.id)
                .where(VibeReport.vibe_id == vibe.id, AIReport.tone == target_tone)
                .order_by(desc(AIReport.version))
                .limit(1)
            )
            report_row = db.scalars(tone_stmt).first()
            if not report_row and vibe.collection_id:
                report_row = db.scalars(
                    select(AIReport)
                    .where(
                        AIReport.collection_id == vibe.collection_id, AIReport.tone == target_tone
                    )
                    .order_by(desc(AIReport.version))
                    .limit(1)
                ).first()

        # 2. Fallback to latest report linked to this vibe or collection
        if not report_row:
            report_stmt = (
                select(AIReport)
                .join(VibeReport, VibeReport.report_id == AIReport.id)
                .where(VibeReport.vibe_id == vibe.id)
                .order_by(desc(AIReport.version))
                .limit(1)
            )
            report_row = db.scalars(report_stmt).first()
        if not report_row and vibe.collection_id:
            report_row = db.scalars(
                select(AIReport)
                .where(AIReport.collection_id == vibe.collection_id)
                .order_by(desc(AIReport.version))
                .limit(1)
            ).first()

        if report_row and report_row.report_data:
            report_dict = report_row.report_data
            if isinstance(report_row.facts, dict):
                facts_dict = dict(report_row.facts)

    if not facts_dict and vibe.collection_id:
        for st in db.scalars(
            select(Statistic).where(Statistic.collection_id == vibe.collection_id)
        ).all():
            if st.value is not None:
                facts_dict[st.metric_key] = st.value

    if vibe.collection_id:
        snap_for_facts = db.scalars(
            select(ProfileSnapshot).where(ProfileSnapshot.collection_id == vibe.collection_id)
        ).first()
        if snap_for_facts:
            if snap_for_facts.follower_count is not None:
                facts_dict.setdefault("follower_count", snap_for_facts.follower_count)
            if snap_for_facts.following_count is not None:
                facts_dict.setdefault("following_count", snap_for_facts.following_count)
            if snap_for_facts.media_count is not None:
                facts_dict.setdefault("total_posts", snap_for_facts.media_count)

    # Error payload if failed
    err_data: VibeErrorData | None = None
    if vibe.error_code:
        err_data = VibeErrorData(code=vibe.error_code, message=vibe.error_message or "Scan failed.")

    # Poll after ms: None when terminal status with report ready, otherwise 1500
    poll_after: int | None = None
    if vibe.status in (JobStatus.QUEUED.value, JobStatus.RUNNING.value) or (
        vibe.status in (JobStatus.COMPLETED.value, JobStatus.PARTIAL.value)
        and vibe.report_state == ReportState.PENDING.value
        and report_dict is None
    ):
        poll_after = 1500

    data = VibeDetailResponseData(
        vibe_id=vibe.public_id,
        status=vibe.status,
        poll_after_ms=poll_after,
        profile=profile_data,
        tone_requested=vibe.tone_requested,
        tone_applied=vibe.tone_applied,
        depth=vibe.depth,
        stage=vibe.stage,
        stages=build_vibe_stages(vibe, db),
        collection=collection_data,
        coverage_summary=coverage,
        error=err_data,
        report_state=vibe.report_state,
        review_state=vibe.review_state,
        facts=facts_dict,
        report=report_dict,
    )
    return SuccessResponse(data=data)


# =============================================================================
# 4.3 List This Device's Vibes (GET /vibes)
# =============================================================================
@router.get("/vibes", response_model=SuccessResponse[VibeHistoryResponseData])
def list_device_vibes(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[VibeHistoryResponseData]:
    """List paginated vibes owned by the caller device (API §4.3)."""
    vibe_repo = VibeRepository(db)
    vibes, total = vibe_repo.list_by_device(device_id, page=page, page_size=page_size)

    items: list[VibeHistoryItem] = []
    for v in vibes:
        archetype = None
        aura = None
        vibe_score = None
        avatar_url = None

        if v.collection_id:
            # Query vibe score & archetype from statistics if computed
            stat_stmt = select(Statistic).where(
                and_(
                    Statistic.collection_id == v.collection_id,
                    Statistic.metric_key.in_(["vibe_score", "archetype"]),
                )
            )
            for st in db.scalars(stat_stmt).all():
                if st.metric_key == "vibe_score" and st.value is not None:
                    vibe_score = int(round(float(st.value)))
                elif st.metric_key == "archetype" and st.details:
                    archetype = st.details.get("name") or st.details.get("archetype")
                    aura = st.details.get("key") or st.details.get("aura")

        if v.collection_id:
            snap_row = db.scalars(
                select(ProfileSnapshot).where(ProfileSnapshot.collection_id == v.collection_id)
            ).first()
            if snap_row and snap_row.avatar_source_url:
                avatar_url = f"/api/v1/media/proxy?u={quote(snap_row.avatar_source_url, safe='')}"

        items.append(
            VibeHistoryItem(
                vibe_id=v.public_id,
                username=v.profile.username if v.profile else "unknown",
                avatar_url=avatar_url,
                status=v.status,
                archetype=archetype,
                aura=aura,
                vibe_score=vibe_score,
                created_at=v.created_at.isoformat(),
                tone_applied=v.tone_applied,
                depth=v.depth,
            )
        )

    return SuccessResponse(
        data=VibeHistoryResponseData(
            items=items,
            page=page,
            page_size=page_size,
            total=total,
        )
    )


# =============================================================================
# 4.4 Report Versions (POST & GET /vibes/{id}/reports)
# =============================================================================
@router.post(
    "/vibes/{vibe_id}/reports",
    response_model=SuccessResponse[dict[str, Any]],
    status_code=status.HTTP_202_ACCEPTED,
)
def create_report_version(
    vibe_id: str,
    body: CreateReportRequest,
    response: Response,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[dict[str, Any]]:
    """Regenerate a report in a different tone using stored collection data (API §4.4)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    if not vibe.collection_id or vibe.status not in (
        JobStatus.COMPLETED.value,
        JobStatus.PARTIAL.value,
    ):
        raise VibeNotReadyException(
            "Cannot regenerate report before data collection has completed."
        )

    report_repo = ReportRepository(db)
    cached = report_repo.find_cached(vibe.collection_id, body.tone.value)
    if cached:
        report_repo.link_vibe(vibe.id, cached.id)
        vibe.tone_requested = body.tone.value
        vibe.tone_applied = cached.tone
        vibe.report_state = cached.state
        db.commit()
        response.status_code = status.HTTP_200_OK
        return SuccessResponse(
            message="Report for this tone is already available",
            data={
                "vibe_id": vibe.public_id,
                "version": cached.version,
                "tone": cached.tone,
                "state": cached.state,
                "cached": True,
            },
        )

    vibe.tone_requested = body.tone.value
    vibe.tone_applied = body.tone.value
    vibe.report_state = ReportState.PENDING.value

    # Queue an AI job for this tone
    job_repo = JobRepository(db)
    job_repo.create_job(
        job_type=JobType.AI_ANALYSIS.value,
        collection_id=vibe.collection_id,
        vibe_id=vibe.id,
        payload={"tone": body.tone.value, "depth": vibe.depth},
    )
    db.commit()

    return SuccessResponse(
        message="Report generation started",
        data={
            "vibe_id": vibe.public_id,
            "tone": body.tone.value,
            "state": ReportState.PENDING.value,
            "cached": False,
        },
    )


@router.get("/vibes/{vibe_id}/reports", response_model=SuccessResponse[list[ReportVersionSummary]])
def list_report_versions(
    vibe_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[list[ReportVersionSummary]]:
    """List all report versions for this vibe's collection (API §4.4)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    if not vibe.collection_id:
        return SuccessResponse(data=[])

    stmt = (
        select(AIReport)
        .where(AIReport.collection_id == vibe.collection_id)
        .order_by(AIReport.version)
    )
    reports = db.scalars(stmt).all()
    summaries = [
        ReportVersionSummary(
            version=r.version,
            tone=r.tone,
            state=r.state,
            created_at=r.created_at.isoformat(),
            model=r.model_name,
            fallback=r.fallback,
        )
        for r in reports
    ]
    return SuccessResponse(data=summaries)


@router.get("/vibes/{vibe_id}/reports/{version}", response_model=SuccessResponse[dict[str, Any]])
def get_report_version(
    vibe_id: str,
    version: int,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[dict[str, Any]]:
    """Get full report for a specific version (API §4.4)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    if not vibe.collection_id:
        raise NotFoundException(f"Report version {version} not found.")

    stmt = select(AIReport).where(
        and_(AIReport.collection_id == vibe.collection_id, AIReport.version == version)
    )
    report = db.scalars(stmt).first()
    if not report or not report.report_data:
        raise NotFoundException(f"Report version {version} not found.")

    return SuccessResponse(data=report.report_data)


# =============================================================================
# 4.5 Retry (POST /vibes/{vibe_id}/retry)
# =============================================================================
@router.post("/vibes/{vibe_id}/retry", response_model=SuccessResponse[dict[str, Any]])
def retry_vibe(
    vibe_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[dict[str, Any]]:
    """Retry a failed scan or fallback report (API §4.5)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    # Allowed only when vibe is failed, or report is failed/fallback
    is_retryable = vibe.status == JobStatus.FAILED.value or vibe.report_state in (
        ReportState.FAILED.value,
        ReportState.FALLBACK.value,
    )
    if not is_retryable:
        raise VibeNotReadyException("Retry is only allowed for failed scans or fallback reports.")

    job_repo = JobRepository(db)
    # Check if there is already an active job for this vibe (idempotent)
    active_stmt = select(Job).where(
        and_(
            Job.vibe_id == vibe.id,
            Job.status.in_([JobStatus.QUEUED.value, JobStatus.RUNNING.value]),
        )
    )
    active_job = db.scalars(active_stmt).first()
    if active_job:
        return SuccessResponse(
            message="Retry job is already in progress",
            data={"vibe_id": vibe.public_id, "status": vibe.status, "poll_after_ms": 1500},
        )

    # If collection exists, retry AI step; otherwise retry collection
    if vibe.collection_id:
        job_repo.create_job(
            job_type=JobType.AI_ANALYSIS.value,
            collection_id=vibe.collection_id,
            vibe_id=vibe.id,
            payload={"tone": vibe.tone_requested, "depth": vibe.depth},
        )
        vibe.status = JobStatus.RUNNING.value
        vibe.stage = StageKey.AI_ANALYSIS.value
    else:
        job_repo.create_job(
            job_type=JobType.COLLECTION.value,
            vibe_id=vibe.id,
            payload={"tone": vibe.tone_requested, "depth": vibe.depth},
        )
        vibe.status = JobStatus.QUEUED.value
        vibe.stage = StageKey.RESOLVE_PROFILE.value

    db.commit()
    return SuccessResponse(
        message="Retry initiated",
        data={"vibe_id": vibe.public_id, "status": vibe.status, "poll_after_ms": 1500},
    )


# =============================================================================
# 4.5b Glow-Up Comparison (GET /vibes/{vibe_id}/glowup/{other_id})
# =============================================================================
@router.get(
    "/vibes/{vibe_id}/glowup/{other_id}", response_model=SuccessResponse[GlowupResponseData]
)
def get_glowup_comparison(
    vibe_id: str,
    other_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[GlowupResponseData]:
    """Compare two scans of the same profile on this device (API §4.5b)."""
    vibe_repo = VibeRepository(db)
    vibe1 = vibe_repo.get_by_public_id(vibe_id)
    vibe2 = vibe_repo.get_by_public_id(other_id)

    if not vibe1 or vibe1.device_id != device_id:
        raise NotFoundException(f"Vibe '{vibe_id}' not found.")
    if not vibe2 or vibe2.device_id != device_id:
        raise NotFoundException(f"Vibe '{other_id}' not found.")

    # Both vibes must belong to the same profile
    if vibe1.profile_id != vibe2.profile_id:
        raise GlowupMismatchException(
            "Glow-up comparisons require two vibes for the exact same profile."
        )

    username = vibe1.profile.username if vibe1.profile else "unknown"

    # Fetch statistics for both vibes
    v1_stats = {}
    v2_stats = {}
    if vibe1.collection_id:
        stmt = select(Statistic).where(Statistic.collection_id == vibe1.collection_id)
        for s in db.scalars(stmt).all():
            v1_stats[s.metric_key] = s
    if vibe2.collection_id:
        stmt = select(Statistic).where(Statistic.collection_id == vibe2.collection_id)
        for s in db.scalars(stmt).all():
            v2_stats[s.metric_key] = s

    # Sample sizes
    s1 = (
        len(db.scalars(select(Post.id).where(Post.collection_id == vibe1.collection_id)).all())
        if vibe1.collection_id
        else 0
    )
    s2 = (
        len(db.scalars(select(Post.id).where(Post.collection_id == vibe2.collection_id)).all())
        if vibe2.collection_id
        else 0
    )

    comparable = True
    reason = None
    if vibe1.depth != vibe2.depth:
        comparable = False
        reason = f"Different scan depths ({vibe1.depth} vs {vibe2.depth})"
    elif max(s1, s2) > 0 and (abs(s1 - s2) / max(s1, s2)) > 0.5:
        comparable = False
        reason = f"Sample sizes differ substantially ({s1} vs {s2} posts)"

    # Compute deltas
    radar_keys = [
        "radar_main_character",
        "radar_chaos",
        "radar_aesthetic",
        "radar_consistency",
        "radar_hype",
        "radar_mystery",
    ]
    radar_deltas: dict[str, GlowupAxisDelta] = {}
    for rk in radar_keys:
        axis_name = rk.replace("radar_", "")
        c_val = (
            float(v1_stats[rk].value) if rk in v1_stats and v1_stats[rk].value is not None else None
        )
        p_val = (
            float(v2_stats[rk].value) if rk in v2_stats and v2_stats[rk].value is not None else None
        )
        delta = round(c_val - p_val, 1) if c_val is not None and p_val is not None else None
        radar_deltas[axis_name] = GlowupAxisDelta(current=c_val, previous=p_val, delta=delta)

    v1_vibe = (
        float(v1_stats["vibe_score"].value)
        if "vibe_score" in v1_stats and v1_stats["vibe_score"].value is not None
        else None
    )
    v2_vibe = (
        float(v2_stats["vibe_score"].value)
        if "vibe_score" in v2_stats and v2_stats["vibe_score"].value is not None
        else None
    )
    vibe_delta = (
        int(round(v1_vibe - v2_vibe)) if v1_vibe is not None and v2_vibe is not None else None
    )

    metrics_diff = {}
    for mk in ["hashtags_per_post", "posts_per_week", "engagement_estimate"]:
        v1_m = (
            float(v1_stats[mk].value) if mk in v1_stats and v1_stats[mk].value is not None else None
        )
        v2_m = (
            float(v2_stats[mk].value) if mk in v2_stats and v2_stats[mk].value is not None else None
        )
        d = round(v1_m - v2_m, 2) if v1_m is not None and v2_m is not None else None
        metrics_diff[mk] = {
            "current": v1_m,
            "previous": v2_m,
            "delta": d,
            "is_estimate": v1_stats[mk].is_estimate if mk in v1_stats else False,
        }

    c1_dt = (
        (vibe1.collection.completed_at or vibe1.collection.created_at).isoformat()
        if vibe1.collection
        else None
    )
    c2_dt = (
        (vibe2.collection.completed_at or vibe2.collection.created_at).isoformat()
        if vibe2.collection
        else None
    )

    return SuccessResponse(
        data=GlowupResponseData(
            profile=username,
            current_vibe_id=vibe1.public_id,
            previous_vibe_id=vibe2.public_id,
            comparable=comparable,
            reason=reason,
            current_sample_size=s1,
            previous_sample_size=s2,
            current_collected_at=c1_dt,
            previous_collected_at=c2_dt,
            vibe_score_delta=vibe_delta,
            radar_deltas=radar_deltas,
            metrics=metrics_diff,
        )
    )


# =============================================================================
# 4.6 Profile Review (POST & GET /vibes/{vibe_id}/review)
# =============================================================================
@router.post(
    "/vibes/{vibe_id}/review",
    response_model=SuccessResponse[ReviewResponseData],
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("20/minute")
def create_profile_review(
    vibe_id: str,
    request: Request,
    response: Response,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[ReviewResponseData]:
    """Start or return on-demand Profile Review (API §4.6, v2.1 addition)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    # Must be completed or partial and collection exists
    if not vibe.collection_id or vibe.status not in (
        JobStatus.COMPLETED.value,
        JobStatus.PARTIAL.value,
    ):
        raise VibeNotReadyException("Review cannot be requested before data analysis is completed.")

    # 1. Check if review already exists in analysis_stages
    stage_repo = StageRepository(db)
    cached_review = stage_repo.find_stage(
        collection_id=vibe.collection_id,
        kind=AnalysisStageKind.REVIEW.value,
        schema_version=2,
        prompt_version=settings.PROMPT_VERSION,
    )
    if cached_review and cached_review.output:
        vibe.review_state = (
            ReviewState.READY.value if not cached_review.fallback else ReviewState.FALLBACK.value
        )
        db.commit()
        response.status_code = status.HTTP_200_OK
        return SuccessResponse(
            message="Profile review loaded from cache",
            data=ReviewResponseData(
                review_state=vibe.review_state,
                poll_after_ms=None,
                review=cached_review.output,
            ),
        )

    # 2. Check if ai_review job is already queued or running (idempotent)
    job_stmt = select(Job).where(
        and_(
            Job.vibe_id == vibe.id,
            Job.job_type == JobType.AI_REVIEW.value,
            Job.status.in_([JobStatus.QUEUED.value, JobStatus.RUNNING.value]),
        )
    )
    existing_job = db.scalars(job_stmt).first()
    if existing_job:
        return SuccessResponse(
            message="Profile review is currently generating",
            data=ReviewResponseData(
                review_state=ReviewState.PENDING.value,
                poll_after_ms=1500,
                review=None,
            ),
        )

    # 3. Check daily review caps (per device and per IP)
    client_ip = get_client_ip(request)
    ip_hash = hash_client_ip(client_ip, settings)
    counter_repo = CounterRepository(db, settings)
    counter_repo.check_review_caps(device_id, ip_hash)

    # 4. Queue review job and mark vibe review_state = pending
    job_repo = JobRepository(db)
    job_repo.create_job(
        job_type=JobType.AI_REVIEW.value,
        vibe_id=vibe.id,
        collection_id=vibe.collection_id,
        payload={},
    )
    vibe.review_state = ReviewState.PENDING.value
    counter_repo.record_review_consumed(device_id, ip_hash)
    db.commit()

    return SuccessResponse(
        message="Profile review generation queued",
        data=ReviewResponseData(
            review_state=ReviewState.PENDING.value,
            poll_after_ms=1500,
            review=None,
        ),
    )


@router.get("/vibes/{vibe_id}/review", response_model=SuccessResponse[ReviewResponseData])
def get_profile_review(
    vibe_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SuccessResponse[ReviewResponseData]:
    """Poll or fetch the on-demand Profile Review (API §4.6)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    if not vibe.collection_id or vibe.status not in (
        JobStatus.COMPLETED.value,
        JobStatus.PARTIAL.value,
    ):
        raise VibeNotReadyException("Review is not ready; scan has not completed yet.")

    if vibe.review_state == ReviewState.NONE.value:
        return SuccessResponse(
            data=ReviewResponseData(
                review_state=ReviewState.NONE.value,
                poll_after_ms=None,
                review=None,
            )
        )

    if vibe.review_state == ReviewState.PENDING.value:
        return SuccessResponse(
            data=ReviewResponseData(
                review_state=ReviewState.PENDING.value,
                poll_after_ms=1500,
                review=None,
            )
        )

    if vibe.review_state in (ReviewState.READY.value, ReviewState.FALLBACK.value):
        stage_repo = StageRepository(db)
        stage = stage_repo.find_stage(
            collection_id=vibe.collection_id,
            kind=AnalysisStageKind.REVIEW.value,
            schema_version=2,
            prompt_version=settings.PROMPT_VERSION,
        )
        review_data = stage.output if stage else None
        return SuccessResponse(
            data=ReviewResponseData(
                review_state=vibe.review_state,
                poll_after_ms=None,
                review=review_data,
            )
        )

    # Failed state
    return SuccessResponse(
        data=ReviewResponseData(
            review_state=ReviewState.FAILED.value,
            poll_after_ms=None,
            review=None,
            error={"code": "REVIEW_FAILED", "message": "Failed to generate profile review."},
        )
    )


# =============================================================================
# 6. Detail Endpoints ("Under the Hood")
# =============================================================================
@router.get("/vibes/{vibe_id}/modules", response_model=SuccessResponse[list[ModuleItemResponse]])
def get_vibe_modules(
    vibe_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[list[ModuleItemResponse]]:
    """List all 22 data modules coverage for this vibe (API §6, §9)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    res_map = {}
    if vibe.collection_id:
        stmt = select(ModuleResult).where(ModuleResult.collection_id == vibe.collection_id)
        for r in db.scalars(stmt).all():
            res_map[r.module_key] = r

    items: list[ModuleItemResponse] = []
    for m in MODULE_REGISTRY:
        row = res_map.get(m.key)
        status_val = row.status if row else ModuleStatus.PENDING.value
        recs = row.records_collected if row else 0
        sampling_val = None
        msg = row.message if row else None

        if row and row.sampling:
            s = row.sampling
            sampling_val = SamplingInfo(
                total_known=s.get("total_known"),
                collected=s.get("collected", 0),
                limit=s.get("limit", 0),
                method=s.get("method", "default"),
                collected_at=s.get("collected_at"),
                partial=s.get("partial", False),
                reason=s.get("reason"),
            )

        items.append(
            ModuleItemResponse(
                key=m.key,
                number=m.number,
                name=MODULE_NAMES.get(m.key, m.key.replace("-", " ").title()),
                status=status_val,
                module_class=m.module_class.value,
                records_collected=recs,
                sampling=sampling_val,
                message=msg,
            )
        )

    return SuccessResponse(data=items)


@router.get(
    "/vibes/{vibe_id}/modules/{module_key}", response_model=SuccessResponse[ModuleDetailResponse]
)
def get_vibe_module_detail(
    vibe_id: str,
    module_key: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[ModuleDetailResponse]:
    """Detail for one module with paginated records and limitations (API §6)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    m_def = next((m for m in MODULE_REGISTRY if m.key == module_key), None)
    if not m_def:
        raise ModuleUnknownException(module_key)

    res_row = None
    if vibe.collection_id:
        stmt = select(ModuleResult).where(
            and_(
                ModuleResult.collection_id == vibe.collection_id,
                ModuleResult.module_key == module_key,
            )
        )
        res_row = db.scalars(stmt).first()

    status_val = res_row.status if res_row else ModuleStatus.PENDING.value
    recs = res_row.records_collected if res_row else 0
    sampling_val = None
    limitations: list[str] = []
    items: list[dict[str, Any]] = []

    if res_row and res_row.sampling:
        s = res_row.sampling
        sampling_val = SamplingInfo(
            total_known=s.get("total_known"),
            collected=s.get("collected", 0),
            limit=s.get("limit", 0),
            method=s.get("method", "default"),
            collected_at=s.get("collected_at"),
            partial=s.get("partial", False),
            reason=s.get("reason"),
        )

    if res_row and res_row.data:
        raw_items = res_row.data.get("items", [])
        total_items = len(raw_items)
        offset = (page - 1) * page_size
        items = raw_items[offset : offset + page_size]
    else:
        total_items = recs

    if not items and vibe.collection_id:
        if module_key in ("posts", "reels"):
            post_stmt = select(Post).where(Post.collection_id == vibe.collection_id)
            if module_key == "reels":
                post_stmt = post_stmt.where(Post.post_type == "reel")
            all_posts = list(db.scalars(post_stmt).all())
            total_items = len(all_posts)
            offset = (page - 1) * page_size
            items = [
                {
                    "shortcode": p.shortcode,
                    "post_type": p.post_type,
                    "caption": p.caption,
                    "posted_at": p.posted_at.isoformat() if p.posted_at else None,
                    "likes_count": p.likes_count,
                    "comments_count": p.comments_count,
                }
                for p in all_posts[offset : offset + page_size]
            ]
        elif module_key == "hashtags":
            from backend.app.db.models.content import Hashtag

            h_stmt = (
                select(Hashtag)
                .where(Hashtag.collection_id == vibe.collection_id)
                .order_by(desc(Hashtag.usage_count))
            )
            all_h = list(db.scalars(h_stmt).all())
            total_items = len(all_h)
            offset = (page - 1) * page_size
            items = [
                {"hashtag": h.hashtag, "usage_count": h.usage_count}
                for h in all_h[offset : offset + page_size]
            ]
        elif module_key == "external-links":
            from backend.app.db.models.content import ExternalLink

            el_stmt = select(ExternalLink).where(ExternalLink.collection_id == vibe.collection_id)
            all_el = list(db.scalars(el_stmt).all())
            total_items = len(all_el)
            offset = (page - 1) * page_size
            items = [
                {"url": el.url, "link_type": el.link_type}
                for el in all_el[offset : offset + page_size]
            ]

    if m_def.module_class == ModuleClass.CONDITIONAL:
        limitations.append("Needs an Instagram login; not collected in this version")
    elif m_def.module_class == ModuleClass.UNSUPPORTED:
        limitations.append("No reliable public API method available; permanently unsupported")

    return SuccessResponse(
        data=ModuleDetailResponse(
            key=m_def.key,
            number=m_def.number,
            name=MODULE_NAMES.get(m_def.key, m_def.key.replace("-", " ").title()),
            status=status_val,
            module_class=m_def.module_class.value,
            records_collected=recs,
            sampling=sampling_val,
            limitations=limitations,
            items=items,
            page=page,
            page_size=page_size,
            total=total_items,
        )
    )


@router.get("/vibes/{vibe_id}/posts", response_model=SuccessResponse[dict[str, Any]])
def get_vibe_posts(
    vibe_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    type: str | None = Query(default=None, pattern="^(image|video|carousel|reel)$"),
    sort: str = Query(default="date", pattern="^(date|likes|comments)$"),
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[dict[str, Any]]:
    """Paginated posts for this vibe with filtering and sorting (API §6)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    if not vibe.collection_id:
        return SuccessResponse(data={"items": [], "page": page, "page_size": page_size, "total": 0})

    conditions = [Post.collection_id == vibe.collection_id]
    if type:
        conditions.append(Post.post_type == type)

    order_col = desc(Post.posted_at)
    if sort == "likes":
        order_col = desc(Post.likes_count)
    elif sort == "comments":
        order_col = desc(Post.comments_count)

    count_stmt = select(Post.id).where(and_(*conditions))
    total = len(db.scalars(count_stmt).all())

    offset = (page - 1) * page_size
    stmt = select(Post).where(and_(*conditions)).order_by(order_col).offset(offset).limit(page_size)
    posts = db.scalars(stmt).all()

    items = [
        {
            "shortcode": p.shortcode,
            "type": p.post_type,
            "caption": p.caption,
            "posted_at": p.posted_at.isoformat() if p.posted_at else None,
            "like_count": p.likes_count,  # Null when hidden (API §2)
            "comment_count": p.comments_count,
            "view_count": p.views_count,
            "thumbnail_url": (
                f"/api/v1/media/proxy?u={quote(p.thumbnail_source_url, safe='')}"
                if p.thumbnail_source_url
                else None
            ),
            "hashtags": p.hashtags,
            "mentions": p.mentions,
            "tagged_users": (p.media_metadata.get("tagged_users", []) if p.media_metadata else []),
            "location_name": p.location_name,
        }
        for p in posts
    ]

    return SuccessResponse(
        data={
            "items": items,
            "page": page,
            "page_size": page_size,
            "total": total,
        }
    )


@router.get("/vibes/{vibe_id}/receipts", response_model=SuccessResponse[dict[str, Any]])
def get_vibe_receipts(
    vibe_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[dict[str, Any]]:
    """Curated standout post receipts for the Dossier strip."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    if not vibe.collection_id:
        return SuccessResponse(data={"items": []})

    posts = list(
        db.scalars(
            select(Post)
            .where(Post.collection_id == vibe.collection_id)
            .order_by(desc(Post.posted_at))
        ).all()
    )
    return SuccessResponse(data={"items": select_receipt_posts(posts, limit=4)})


@router.get("/vibes/{vibe_id}/statistics", response_model=SuccessResponse[list[dict[str, Any]]])
def get_vibe_statistics(
    vibe_id: str,
    device_id: str = Depends(get_device_id),
    db: Session = Depends(get_db),
) -> SuccessResponse[list[dict[str, Any]]]:
    """Get calculated statistical metrics for this vibe (API §6)."""
    vibe_repo = VibeRepository(db)
    vibe = vibe_repo.get_by_public_id(vibe_id)
    if not vibe or vibe.device_id != device_id:
        raise NotFoundException("Vibe not found.")

    if not vibe.collection_id:
        return SuccessResponse(data=[])

    stmt = (
        select(Statistic)
        .where(Statistic.collection_id == vibe.collection_id)
        .order_by(Statistic.metric_key)
    )
    stats = db.scalars(stmt).all()

    items = [
        {
            "key": s.metric_key,
            "value": float(s.value) if s.value is not None else None,
            "sample_size": s.sample_size,
            "period": s.period,
            "is_estimate": s.is_estimate,
            "formula": s.details.get("formula") if s.details else None,
        }
        for s in stats
    ]
    return SuccessResponse(data=items)
