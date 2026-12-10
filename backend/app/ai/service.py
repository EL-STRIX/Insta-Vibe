"""AI Service coordinating dataset loading, passes execution, and persistence (AI Analysis §13)."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from backend.app.ai.analyst import run_analyst_pass
from backend.app.ai.digest import build_analyst_digest, build_review_digest, build_writer_digest
from backend.app.ai.groq_client import GroqClient
from backend.app.ai.loader import load_profile_dataset
from backend.app.ai.review import run_review_pass
from backend.app.ai.safety import check_profile_safety
from backend.app.ai.writer import run_writer_pass
from backend.app.core.constants import (
    AnalysisStageKind,
    Depth,
    JobStatus,
    ReportState,
    ReviewState,
    Tone,
)
from backend.app.db.models.ai import AIReport
from backend.app.db.models.vibe import Vibe
from backend.app.db.repositories.ai_repository import ReportRepository, StageRepository

logger = logging.getLogger(__name__)


def compute_input_hash(data: Any) -> str:
    raw = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


class AIService:
    def __init__(self, db: Session, client: GroqClient | None = None) -> None:
        self.db = db
        self.client = client or GroqClient()
        self.report_repo = ReportRepository(db)
        self.stage_repo = StageRepository(db)

    def generate_vibe_report(self, vibe_id: int) -> AIReport:
        """Run Analyst and Writer passes, persist the stage and report, and update vibe."""
        vibe = self.db.get(Vibe, vibe_id)
        if not vibe:
            raise ValueError(f"Vibe with id {vibe_id} not found.")

        collection_id = vibe.collection_id
        if not collection_id:
            raise ValueError(f"Vibe {vibe_id} has no collection attached.")

        # 1. Load sanitized profile dataset
        dataset = load_profile_dataset(collection_id, self.db)

        # 2. Check safety and minor detection
        safety_result = check_profile_safety(dataset.bio, [p.caption for p in dataset.posts])

        # 3. Check cache for identical collection, tone, schema, and prompt version
        tone_val = getattr(vibe, "tone_applied", None) or getattr(vibe, "tone_requested", "medium")
        if hasattr(tone_val, "value"):
            tone_val = tone_val.value
        cached_report = self.report_repo.find_cached(
            collection_id=collection_id,
            tone=tone_val,
        )
        if cached_report:
            logger.info(
                "Found cached AI report id=%s for collection=%s", cached_report.id, collection_id
            )
            self.report_repo.link_vibe(vibe.id, cached_report.id)
            vibe.status = JobStatus.COMPLETED.value
            vibe.report_state = cached_report.state
            self.db.flush()
            return cached_report

        # 4. Check or run Pass 1: Analyst
        depth_enum = Depth(vibe.depth.value if hasattr(vibe.depth, "value") else str(vibe.depth))
        analysis_stage = self.stage_repo.find_stage(
            collection_id=collection_id,
            kind=AnalysisStageKind.ANALYSIS.value,
        )

        analyst_dossier = build_analyst_digest(dataset, depth=depth_enum)
        analyst_dossier["is_possible_minor"] = safety_result.is_possible_minor

        if analysis_stage and analysis_stage.output:
            analysis_data = analysis_stage.output
            logger.info("Reusing existing Pass 1 Analysis stage for collection=%s", collection_id)
        else:
            logger.info(
                "Running Pass 1 Analyst for collection=%s (depth=%s)",
                collection_id,
                depth_enum.value,
            )

            def save_batch_cb(batch_no: int, b_data: dict[str, Any]) -> None:
                b_hash = compute_input_hash(b_data)
                self.stage_repo.save_stage(
                    collection_id=collection_id,
                    kind=AnalysisStageKind.ANALYSIS_BATCH.value,
                    input_hash=b_hash,
                    output=b_data,
                    batch_no=batch_no,
                )
                self.db.commit()

            # Release any open SQLite transaction before slow Groq HTTP calls
            self.db.commit()

            analysis_data, ladder_level, token_usage, latency = run_analyst_pass(
                dossier=analyst_dossier,
                depth=depth_enum.value,
                groq_client=self.client,
                batch_saver_cb=save_batch_cb,
            )

            stage_hash = compute_input_hash(analyst_dossier)
            self.stage_repo.save_stage(
                collection_id=collection_id,
                kind=AnalysisStageKind.ANALYSIS.value,
                input_hash=stage_hash,
                output=analysis_data,
                batch_no=0,
                fallback=(ladder_level == 6),
                repair_level=ladder_level,
                token_usage=token_usage,
                latency_ms=int(latency * 1000),
            )
            self.db.commit()

        # 5. Run Pass 2: Writer
        tone_enum = Tone(tone_val)
        writer_dossier = build_writer_digest(analysis_data, dataset, tone=tone_enum)
        writer_dossier["is_possible_minor"] = safety_result.is_possible_minor

        self.db.commit()

        report_data, w_ladder_level, w_token_usage, w_latency = run_writer_pass(
            dossier=writer_dossier,
            analysis=analysis_data,
            requested_tone=tone_val,
            groq_client=self.client,
        )

        # 6. Save AI Report and link to Vibe
        facts_dict = {k: v.get("value") for k, v in dataset.statistics.items()}
        is_fallback = w_ladder_level >= 5 or report_data.get("meta", {}).get("fallback", False)
        report_state = ReportState.FALLBACK.value if is_fallback else ReportState.READY.value

        ai_report = self.report_repo.create_report(
            collection_id=collection_id,
            tone=tone_val,
            facts=facts_dict,
            state=report_state,
            report_data=report_data,
            provider="groq" if not is_fallback else "template",
            fallback=is_fallback,
            repair_level=w_ladder_level,
            limitations=report_data.get("limitations", []),
            token_usage=w_token_usage,
            latency_ms=int(w_latency * 1000),
        )

        self.report_repo.link_vibe(vibe.id, ai_report.id)

        # 7. Update Vibe status
        vibe.status = JobStatus.COMPLETED.value
        vibe.stage = "analysis_complete"
        vibe.report_state = report_state
        vibe.tone_applied = tone_val
        self.db.flush()

        return ai_report

    def generate_profile_review(self, vibe_id: int) -> dict[str, Any]:
        """Run on-demand Profile Review pass, persist stage, and update vibe review state."""
        vibe = self.db.get(Vibe, vibe_id)
        if not vibe:
            raise ValueError(f"Vibe with id {vibe_id} not found.")

        collection_id = vibe.collection_id
        if not collection_id:
            raise ValueError(f"Vibe {vibe_id} has no collection attached.")

        # Check existing review stage
        review_stage = self.stage_repo.find_stage(
            collection_id=collection_id,
            kind=AnalysisStageKind.REVIEW.value,
        )
        if review_stage and review_stage.output:
            logger.info("Found existing review stage for collection=%s", collection_id)
            vibe.review_state = ReviewState.READY.value
            self.db.flush()
            return review_stage.output

        # Ensure Analysis stage exists
        analysis_stage = self.stage_repo.find_stage(
            collection_id=collection_id,
            kind=AnalysisStageKind.ANALYSIS.value,
        )
        dataset = load_profile_dataset(collection_id, self.db)

        if not analysis_stage or not analysis_stage.output:
            # Run analyst pass if not already run
            depth_enum = Depth(
                vibe.depth.value if hasattr(vibe.depth, "value") else str(vibe.depth)
            )
            analyst_dossier = build_analyst_digest(dataset, depth=depth_enum)
            analysis_data, a_lvl, a_tok, a_lat = run_analyst_pass(
                dossier=analyst_dossier,
                depth=depth_enum.value,
                groq_client=self.client,
            )
            stage_hash = compute_input_hash(analyst_dossier)
            self.stage_repo.save_stage(
                collection_id=collection_id,
                kind=AnalysisStageKind.ANALYSIS.value,
                input_hash=stage_hash,
                output=analysis_data,
                batch_no=0,
                fallback=(a_lvl == 6),
                repair_level=a_lvl,
                token_usage=a_tok,
                latency_ms=int(a_lat * 1000),
            )
            self.db.commit()
        else:
            analysis_data = analysis_stage.output

        # Build review digest
        review_dossier = build_review_digest(analysis_data, dataset)
        self.db.commit()

        review_data, r_level, r_tokens, r_latency = run_review_pass(
            dossier=review_dossier,
            analysis=analysis_data,
            groq_client=self.client,
        )

        r_hash = compute_input_hash(review_dossier)
        is_fallback = r_level >= 5 or review_data.get("meta", {}).get("fallback", False)
        self.stage_repo.save_stage(
            collection_id=collection_id,
            kind=AnalysisStageKind.REVIEW.value,
            input_hash=r_hash,
            output=review_data,
            batch_no=0,
            fallback=is_fallback,
            repair_level=r_level,
            token_usage=r_tokens,
            latency_ms=int(r_latency * 1000),
        )

        vibe.review_state = ReviewState.FALLBACK.value if is_fallback else ReviewState.READY.value
        self.db.flush()

        return review_data
