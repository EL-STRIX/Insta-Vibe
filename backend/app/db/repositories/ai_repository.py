"""Repositories for AI Reports, Analysis Stages, and Daily Counters (Database §7, §8.4)."""

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import and_, desc, select
from sqlalchemy.orm import Session

from backend.app.core.constants import ReportState
from backend.app.db.models.ai import AIReport, AnalysisStage, VibeReport
from backend.app.db.models.operational import ScanCounter


class ReportRepository:
    def __init__(self, db: Session):
        self.db = db

    def find_cached(
        self,
        collection_id: int,
        tone: str,
        schema_version: int = 2,
        prompt_version: int = 2,
    ) -> AIReport | None:
        """Lookup cached ready report for collection, tone, schema and prompt version."""
        stmt = (
            select(AIReport)
            .where(
                and_(
                    AIReport.collection_id == collection_id,
                    AIReport.tone == tone,
                    AIReport.schema_version == schema_version,
                    AIReport.prompt_version == prompt_version,
                    AIReport.state.in_([ReportState.READY.value, ReportState.FALLBACK.value]),
                )
            )
            .order_by(desc(AIReport.version))
            .limit(1)
        )
        return self.db.scalars(stmt).first()

    def get_latest_version_no(self, collection_id: int) -> int:
        stmt = (
            select(AIReport.version)
            .where(AIReport.collection_id == collection_id)
            .order_by(desc(AIReport.version))
            .limit(1)
        )
        val = self.db.scalars(stmt).first()
        return val or 0

    def create_report(
        self,
        collection_id: int,
        tone: str,
        facts: dict[str, Any],
        state: str = ReportState.READY.value,
        report_data: dict[str, Any] | None = None,
        provider: str = "groq",
        model_name: str | None = None,
        prompt_version: int = 2,
        schema_version: int = 2,
        fallback: bool = False,
        repair_level: int = 0,
        limitations: list[str] | None = None,
        token_usage: dict[str, Any] | None = None,
        latency_ms: int | None = None,
    ) -> AIReport:
        version = self.get_latest_version_no(collection_id) + 1
        report = AIReport(
            collection_id=collection_id,
            version=version,
            tone=tone,
            state=state,
            provider=provider,
            model_name=model_name,
            prompt_version=prompt_version,
            schema_version=schema_version,
            fallback=fallback,
            repair_level=repair_level,
            facts=facts,
            report_data=report_data,
            limitations=limitations,
            token_usage=token_usage,
            latency_ms=latency_ms,
            created_at=datetime.now(UTC),
        )
        self.db.add(report)
        self.db.flush()
        return report

    def link_vibe(self, vibe_id: int, report_id: int) -> None:
        stmt = select(VibeReport).where(
            and_(VibeReport.vibe_id == vibe_id, VibeReport.report_id == report_id)
        )
        if not self.db.scalars(stmt).first():
            link = VibeReport(vibe_id=vibe_id, report_id=report_id)
            self.db.add(link)
            self.db.flush()


class StageRepository:
    def __init__(self, db: Session):
        self.db = db

    def find_stage(
        self,
        collection_id: int,
        kind: str,
        prompt_version: int = 2,
        schema_version: int = 2,
        batch_no: int = 0,
    ) -> AnalysisStage | None:
        stmt = select(AnalysisStage).where(
            and_(
                AnalysisStage.collection_id == collection_id,
                AnalysisStage.kind == kind,
                AnalysisStage.batch_no == batch_no,
                AnalysisStage.prompt_version == prompt_version,
                AnalysisStage.schema_version == schema_version,
            )
        )
        return self.db.scalars(stmt).first()

    def save_stage(
        self,
        collection_id: int,
        kind: str,
        input_hash: str,
        output: dict[str, Any],
        batch_no: int = 0,
        prompt_version: int = 2,
        schema_version: int = 2,
        fallback: bool = False,
        model_name: str | None = None,
        repair_level: int | None = None,
        token_usage: dict[str, Any] | None = None,
        latency_ms: int | None = None,
    ) -> AnalysisStage:
        stmt = select(AnalysisStage).where(
            and_(
                AnalysisStage.collection_id == collection_id,
                AnalysisStage.kind == kind,
                AnalysisStage.batch_no == batch_no,
                AnalysisStage.input_hash == input_hash,
            )
        )
        stage = self.db.scalars(stmt).first()
        if not stage:
            stage = AnalysisStage(
                collection_id=collection_id,
                kind=kind,
                batch_no=batch_no,
                prompt_version=prompt_version,
                schema_version=schema_version,
                input_hash=input_hash,
                output=output,
                fallback=fallback,
                model_name=model_name,
                repair_level=repair_level,
                token_usage=token_usage,
                latency_ms=latency_ms,
                created_at=datetime.now(UTC),
            )
            self.db.add(stage)
        else:
            stage.output = output
            stage.fallback = fallback
            stage.model_name = model_name
            stage.repair_level = repair_level
            stage.token_usage = token_usage
            stage.latency_ms = latency_ms

        self.db.flush()
        return stage


class CounterRepository:
    def __init__(self, db: Session):
        self.db = db

    def increment(self, counter: str, scope: str, scope_key: str, day: date | None = None) -> int:
        target_day = day or datetime.now(UTC).date()
        stmt = select(ScanCounter).where(
            and_(
                ScanCounter.counter == counter,
                ScanCounter.scope == scope,
                ScanCounter.scope_key == scope_key,
                ScanCounter.day == target_day,
            )
        )
        row = self.db.scalars(stmt).first()
        if not row:
            row = ScanCounter(
                counter=counter,
                scope=scope,
                scope_key=scope_key,
                day=target_day,
                count=1,
            )
            self.db.add(row)
        else:
            row.count += 1
        self.db.flush()
        return row.count

    def get_count(self, counter: str, scope: str, scope_key: str, day: date | None = None) -> int:
        target_day = day or datetime.now(UTC).date()
        stmt = select(ScanCounter.count).where(
            and_(
                ScanCounter.counter == counter,
                ScanCounter.scope == scope,
                ScanCounter.scope_key == scope_key,
                ScanCounter.day == target_day,
            )
        )
        val = self.db.scalars(stmt).first()
        return val or 0
