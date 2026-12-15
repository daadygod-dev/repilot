"""Durable generation jobs with an explicit state machine, leases, and recovery."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Protocol

from .artifacts import ArtifactService
from .audit import AuditService
from .config import Settings
from .credits import CreditService
from .db import Database, UniqueViolationError
from .entitlements import EntitlementService
from .errors import ConflictError, NotFoundError, ServiceError, ValidationError
from .util import dumps, iso_after, isoformat, loads, new_id, utc_now

REQUEST_TEXT_MAX = 100_000


class JobStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    VALIDATING = "validating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


LEGAL_TRANSITIONS: dict[str, set[str]] = {
    JobStatus.QUEUED.value: {JobStatus.PROCESSING.value, JobStatus.CANCELLED.value},
    JobStatus.PROCESSING.value: {JobStatus.VALIDATING.value, JobStatus.FAILED.value, JobStatus.CANCELLED.value},
    JobStatus.VALIDATING.value: {JobStatus.COMPLETED.value, JobStatus.FAILED.value},
    JobStatus.COMPLETED.value: set(),
    JobStatus.FAILED.value: set(),
    JobStatus.CANCELLED.value: set(),
}


@dataclass(frozen=True)
class Job:
    id: str
    user_id: str
    project_id: str | None
    output_format: str
    status: str
    ir_version: str
    kb_version: str
    core_version: str
    reservation_id: str | None
    validation_report: dict | None
    failure_code: str | None
    failure_message: str | None
    created_at: str
    updated_at: str
    attempts: int
    lease_expires_at: str | None


@dataclass(frozen=True)
class ArtifactInput:
    filename: str
    content: bytes
    content_type: str = "application/octet-stream"


@dataclass(frozen=True)
class ProcessorOutcome:
    success: bool
    validation_report: dict = field(default_factory=dict)
    failure_code: str | None = None
    failure_message: str | None = None
    artifact: ArtifactInput | None = None


class JobProcessor(Protocol):
    def __call__(self, job: Job) -> ProcessorOutcome: ...


def _job(row: sqlite3.Row) -> Job:
    return Job(
        id=row["id"],
        user_id=row["user_id"],
        project_id=row["project_id"],
        output_format=row["output_format"],
        status=row["status"],
        ir_version=row["ir_version"],
        kb_version=row["kb_version"],
        core_version=row["core_version"],
        reservation_id=row["reservation_id"],
        validation_report=loads(row["validation_report"]),
        failure_code=row["failure_code"],
        failure_message=row["failure_message"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        attempts=row["attempts"],
        lease_expires_at=row["lease_expires_at"],
    )


def _request_hash(request_text: str, output_format: str, project_id: str | None) -> str:
    payload = dumps({"request_text": request_text, "output_format": output_format, "project_id": project_id})
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class JobService:
    def __init__(
        self,
        database: Database,
        entitlements: EntitlementService,
        credits: CreditService,
        settings: Settings,
        artifacts: ArtifactService | None = None,
        audit: AuditService | None = None,
        kb_version: str = "unknown",
        core_version: str = "unknown",
    ) -> None:
        self.db = database
        self.entitlements = entitlements
        self.credits = credits
        self.settings = settings
        self.artifacts = artifacts
        self.audit = audit
        self.kb_version = kb_version
        self.core_version = core_version

    # -- creation ---------------------------------------------------------
    def create(
        self,
        user_id: str,
        request_text: str,
        output_format: str,
        idempotency_key: str,
        project_id: str | None = None,
    ) -> Job:
        if not isinstance(request_text, str) or not 1 <= len(request_text) <= REQUEST_TEXT_MAX:
            raise ValidationError("REQUEST_TEXT_INVALID", f"Request text must be 1-{REQUEST_TEXT_MAX} characters")
        if output_format not in ("pkt", "pka"):
            raise ValidationError("OUTPUT_FORMAT_INVALID", "Output format must be pkt or pka")
        if not idempotency_key or len(idempotency_key) > 200:
            raise ValidationError("IDEMPOTENCY_KEY_REQUIRED", "A valid idempotency key is required")
        request_hash = _request_hash(request_text, output_format, project_id)

        existing = self._find_by_key(user_id, idempotency_key)
        if existing:
            if self._stored_hash(existing.id) != request_hash:
                raise ConflictError("IDEMPOTENCY_KEY_REUSE", "The idempotency key was used with a different request")
            return existing

        if project_id is not None:
            with self.db.read() as connection:
                owned = connection.execute(
                    "SELECT id FROM projects WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
                    (project_id, user_id),
                ).fetchone()
            if owned is None:
                raise NotFoundError("PROJECT_NOT_FOUND", "Project not found")

        self.entitlements.require(user_id, [output_format])
        plan = self.entitlements.plan_for_user(user_id)
        cost = plan.cost_for(output_format)
        reservation = self.credits.reserve(
            user_id,
            cost,
            f"job:{idempotency_key}",
            request_hash,
            ttl_seconds=self.settings.reservation_ttl_seconds,
        )

        job_id = new_id("job")
        now = isoformat()
        try:
            with self.db.transaction() as connection:
                existing_row = connection.execute(
                    "SELECT * FROM jobs WHERE user_id = ? AND idempotency_key = ?", (user_id, idempotency_key)
                ).fetchone()
                if existing_row is not None:
                    return _job(existing_row)
                connection.execute(
                    "INSERT INTO jobs(id, user_id, project_id, idempotency_key, request_hash, output_format, request_text, status, "
                    "ir_version, kb_version, core_version, reservation_id, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, 'queued', '1.0', ?, ?, ?, ?, ?)",
                    (job_id, user_id, project_id, idempotency_key, request_hash, output_format, request_text, self.kb_version, self.core_version, reservation.id, now, now),
                )
                connection.execute("UPDATE credit_reservations SET job_id = ? WHERE id = ?", (job_id, reservation.id))
        except UniqueViolationError:
            existing = self._find_by_key(user_id, idempotency_key)
            if existing:
                return existing
            self.credits.release(reservation.id, "job-creation-failed", user_id=user_id)
            raise
        if self.audit:
            self.audit.record("job.created", "job", job_id, actor_user_id=user_id, metadata={"output_format": output_format})
        return self.get(user_id, job_id)

    def _find_by_key(self, user_id: str, key: str) -> Job | None:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE user_id = ? AND idempotency_key = ?", (user_id, key)).fetchone()
        return _job(row) if row else None

    def _stored_hash(self, job_id: str) -> str:
        with self.db.read() as connection:
            row = connection.execute("SELECT request_hash FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return row["request_hash"]

    # -- reads -------------------------------------------------------------
    def get(self, user_id: str, job_id: str) -> Job:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM jobs WHERE id = ? AND user_id = ?", (job_id, user_id)).fetchone()
        if row is None:
            raise NotFoundError("JOB_NOT_FOUND", "Job not found")
        return _job(row)

    def list(self, user_id: str, limit: int = 100) -> list[Job]:
        with self.db.read() as connection:
            rows = connection.execute(
                "SELECT * FROM jobs WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, min(max(limit, 1), 1000)),
            ).fetchall()
        return [_job(row) for row in rows]

    # -- state machine -----------------------------------------------------
    def _transition(self, job_id: str, allowed_from: set[str], to_status: str, updates: dict | None = None) -> Job:
        now = isoformat()
        with self.db.transaction() as connection:
            select_sql = "SELECT * FROM jobs WHERE id = ?"
            if self.db.dialect == "postgresql":
                select_sql += " FOR UPDATE"
            row = connection.execute(select_sql, (job_id,)).fetchone()
            if row is None:
                raise NotFoundError("JOB_NOT_FOUND", "Job not found")
            if row["status"] == to_status:
                return _job(row)
            if row["status"] not in allowed_from or to_status not in LEGAL_TRANSITIONS.get(row["status"], set()):
                raise ConflictError("JOB_INVALID_TRANSITION", f"Cannot move job from {row['status']} to {to_status}")
            assignments = {"status": to_status, "updated_at": now}
            assignments.update(updates or {})
            columns = ", ".join(f"{key} = ?" for key in assignments)
            cursor = connection.execute(
                f"UPDATE jobs SET {columns} WHERE id = ? AND status = ?",
                (*assignments.values(), job_id, row["status"]),
            )
            if cursor.rowcount != 1:
                current = connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
                if current is not None and current["status"] == to_status:
                    return _job(current)
                raise ConflictError("JOB_CONCURRENT_UPDATE", "Job changed concurrently")
            updated = connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return _job(updated)

    def claim_next(self, worker_id: str = "worker-1", lease_seconds: int | None = None) -> Job | None:
        lease = lease_seconds or self.settings.job_lease_seconds
        now = isoformat()
        with self.db.transaction() as connection:
            select_sql = "SELECT * FROM jobs WHERE status = 'queued' ORDER BY created_at LIMIT 1"
            if self.db.dialect == "postgresql":
                select_sql += " FOR UPDATE SKIP LOCKED"
            row = connection.execute(select_sql).fetchone()
            if row is None:
                return None
            cursor = connection.execute(
                "UPDATE jobs SET status = 'processing', attempts = attempts + 1, started_at = COALESCE(started_at, ?), "
                "lease_expires_at = ?, updated_at = ? WHERE id = ? AND status = 'queued'",
                (now, iso_after(lease), now, row["id"]),
            )
            if cursor.rowcount != 1:
                return None
            updated = connection.execute("SELECT * FROM jobs WHERE id = ?", (row["id"],)).fetchone()
        return _job(updated)

    def mark_validating(self, job_id: str) -> Job:
        return self._transition(job_id, {"processing"}, "validating", {"lease_expires_at": iso_after(self.settings.job_lease_seconds)})

    def complete(self, job_id: str, validation_report: dict | None = None, artifact_id: str | None = None) -> Job:
        job = self._transition(
            job_id,
            {"processing", "validating"},
            "completed",
            {"validation_report": dumps(validation_report or {}), "finished_at": isoformat(), "lease_expires_at": None},
        )
        # Credit finalization follows job state; reconcile() repairs a crash window.
        try:
            if job.reservation_id:
                self.credits.commit(job.reservation_id, user_id=job.user_id)
        except ServiceError:
            pass
        if self.audit:
            self.audit.record("job.completed", "job", job_id, actor_user_id=job.user_id, metadata={"artifact_id": artifact_id})
        return job

    def fail(self, job_id: str, code: str, message: str) -> Job:
        job = self._transition(
            job_id,
            {"processing", "validating"},
            "failed",
            {"failure_code": code, "failure_message": message, "finished_at": isoformat(), "lease_expires_at": None},
        )
        try:
            if job.reservation_id:
                self.credits.release(job.reservation_id, reason=code, user_id=job.user_id)
        except ServiceError:
            pass
        if self.audit:
            self.audit.record("job.failed", "job", job_id, actor_user_id=job.user_id, metadata={"code": code})
        return job

    def cancel(self, user_id: str, job_id: str) -> Job:
        job = self.get(user_id, job_id)
        if job.status in (JobStatus.COMPLETED.value, JobStatus.FAILED.value, JobStatus.CANCELLED.value):
            raise ConflictError("JOB_NOT_CANCELLABLE", f"Job is already {job.status}")
        cancelled = self._transition(job_id, {"queued", "processing"}, "cancelled", {"finished_at": isoformat(), "lease_expires_at": None})
        if cancelled.reservation_id:
            try:
                self.credits.release(cancelled.reservation_id, reason="cancelled", user_id=user_id)
            except ServiceError:
                pass
        if self.audit:
            self.audit.record("job.cancelled", "job", job_id, actor_user_id=user_id)
        return cancelled

    # -- recovery and reconciliation -------------------------------------
    def recover_expired(self, now=None) -> dict:
        moment = now or utc_now()
        requeued: list[str] = []
        failed: list[str] = []
        with self.db.transaction() as connection:
            rows = connection.execute(
                "SELECT * FROM jobs WHERE status IN ('processing','validating') AND lease_expires_at IS NOT NULL AND lease_expires_at < ?",
                (isoformat(moment),),
            ).fetchall()
            for row in rows:
                if row["attempts"] < self.settings.job_max_attempts:
                    cursor = connection.execute(
                        "UPDATE jobs SET status = 'queued', lease_expires_at = NULL, updated_at = ? WHERE id = ? AND status IN ('processing','validating')",
                        (isoformat(moment), row["id"]),
                    )
                    if cursor.rowcount == 1:
                        requeued.append(row["id"])
                else:
                    cursor = connection.execute(
                        "UPDATE jobs SET status = 'failed', failure_code = 'LEASE_EXPIRED', failure_message = 'Worker lease expired', "
                        "finished_at = ?, lease_expires_at = NULL, updated_at = ? WHERE id = ? AND status IN ('processing','validating')",
                        (isoformat(moment), isoformat(moment), row["id"]),
                    )
                    if cursor.rowcount == 1:
                        failed.append(row["id"])
        for job_id in failed:
            with self.db.read() as connection:
                row = connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if row and row["reservation_id"]:
                try:
                    self.credits.release(row["reservation_id"], reason="lease-expired", user_id=row["user_id"])
                except ServiceError:
                    pass
        return {"requeued": requeued, "failed": failed}

    def reconcile(self, limit: int = 1000) -> dict:
        consumed = 0
        released = 0
        with self.db.read() as connection:
            completed = connection.execute(
                "SELECT * FROM jobs WHERE status = 'completed' AND reservation_id IS NOT NULL LIMIT ?", (limit,)
            ).fetchall()
            closed = connection.execute(
                "SELECT * FROM jobs WHERE status IN ('failed','cancelled') AND reservation_id IS NOT NULL LIMIT ?", (limit,)
            ).fetchall()
        for row in completed:
            try:
                self.credits.commit(row["reservation_id"], user_id=row["user_id"])
                consumed += 1
            except ServiceError:
                pass
        for row in closed:
            try:
                self.credits.release(row["reservation_id"], reason=row["failure_code"] or "closed", user_id=row["user_id"])
                released += 1
            except ServiceError:
                pass
        return {"committed": consumed, "released": released}

    # -- worker ------------------------------------------------------------
    def process_once(self, processor: Callable[[Job], ProcessorOutcome], worker_id: str = "worker-1") -> Job | None:
        job = self.claim_next(worker_id)
        if job is None:
            return None
        try:
            outcome = processor(job)
        except Exception as exc:  # noqa: BLE001 - worker must contain processor failures
            outcome = ProcessorOutcome(False, failure_code="PROCESSOR_ERROR", failure_message=type(exc).__name__)
        if not outcome.success:
            return self.fail(job.id, outcome.failure_code or "PROCESSING_FAILED", outcome.failure_message or "Processing failed")
        self.mark_validating(job.id)
        artifact_id = None
        if outcome.artifact is not None:
            if self.artifacts is None:
                return self.fail(job.id, "ARTIFACT_SERVICE_UNAVAILABLE", "No artifact service is configured")
            try:
                stored = self.artifacts.store(
                    job.user_id,
                    outcome.artifact.filename,
                    outcome.artifact.content,
                    outcome.artifact.content_type,
                    job_id=job.id,
                )
                artifact_id = stored.id
            except ServiceError as exc:
                return self.fail(job.id, exc.code, exc.message)
        return self.complete(job.id, outcome.validation_report, artifact_id)
