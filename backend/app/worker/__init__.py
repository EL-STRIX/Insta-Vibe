"""Worker package exports (TRD §5, Architecture §5)."""

from backend.app.worker.circuit_breaker import CircuitBreaker
from backend.app.worker.claim import claim_next_job, is_collector_busy
from backend.app.worker.recovery import recover_stale_jobs, update_job_heartbeat
from backend.app.worker.worker import WorkerLoop

__all__ = [
    "CircuitBreaker",
    "WorkerLoop",
    "claim_next_job",
    "is_collector_busy",
    "recover_stale_jobs",
    "update_job_heartbeat",
]
