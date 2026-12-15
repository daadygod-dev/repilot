"""Private artifact metadata and storage.

No Packet Tracer artifact can be stored in this phase: `.pkt`, `.pka`, and
`.pkz` are refused because no authorized exporter exists.
"""
from __future__ import annotations

import hashlib
import os
import time
from dataclasses import dataclass
from pathlib import Path

from .audit import AuditService
from .config import Settings
from .db import Database
from .errors import AuthenticationError, ConflictError, NotFoundError, ServiceError, ValidationError
from .security import ensure_within, safe_filename, sign_payload, verify_signed_payload
from .util import iso_after, isoformat, new_id, parse_iso, utc_now

FORBIDDEN_EXTENSIONS = (".pkt", ".pka", ".pkz")


@dataclass(frozen=True)
class Artifact:
    id: str
    user_id: str
    job_id: str | None
    filename: str
    content_type: str
    sha256: str
    size_bytes: int
    storage_key: str
    created_at: str
    expires_at: str | None
    deleted_at: str | None


@dataclass(frozen=True)
class DownloadToken:
    token: str
    expires_at_epoch: int


def _artifact(row) -> Artifact:
    return Artifact(
        row["id"], row["user_id"], row["job_id"], row["filename"], row["content_type"],
        row["sha256"], row["size_bytes"], row["storage_key"], row["created_at"],
        row["expires_at"], row["deleted_at"],
    )


class ArtifactService:
    def __init__(self, database: Database, settings: Settings, audit: AuditService | None = None) -> None:
        self.db = database
        self.settings = settings
        self.audit = audit
        self.root = Path(settings.artifact_root) / "artifacts"
        self.root.mkdir(parents=True, exist_ok=True)

    def store(
        self,
        user_id: str,
        filename: str,
        content: bytes,
        content_type: str = "application/octet-stream",
        job_id: str | None = None,
        retention_seconds: int | None = None,
    ) -> Artifact:
        name = safe_filename(filename)
        if Path(name).suffix.lower() in FORBIDDEN_EXTENSIONS:
            raise ValidationError(
                "ARTIFACT_FORMAT_NOT_AUTHORIZED",
                "Packet Tracer artifacts cannot be stored until an authorized exporter exists",
            )
        if not isinstance(content, (bytes, bytearray)) or not content:
            raise ValidationError("ARTIFACT_CONTENT_INVALID", "Artifact content must be non-empty bytes")
        if len(content) > self.settings.max_artifact_bytes:
            raise ValidationError("ARTIFACT_TOO_LARGE", f"Artifact exceeds {self.settings.max_artifact_bytes} bytes")
        if job_id is not None:
            with self.db.read() as connection:
                owned = connection.execute("SELECT user_id FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if owned is None or owned["user_id"] != user_id:
                raise NotFoundError("JOB_NOT_FOUND", "Job not found")

        artifact_id = new_id("art")
        digest = hashlib.sha256(bytes(content)).hexdigest()
        storage_key = f"{user_id}/{artifact_id}.bin"
        target = ensure_within(self.root, storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(".tmp")
        try:
            temp.write_bytes(bytes(content))
            os.replace(temp, target)
            now = isoformat()
            expires_at = iso_after(retention_seconds) if retention_seconds else None
            with self.db.transaction() as connection:
                connection.execute(
                    "INSERT INTO artifacts(id, user_id, job_id, filename, content_type, sha256, size_bytes, storage_key, created_at, expires_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (artifact_id, user_id, job_id, name, content_type, digest, len(content), storage_key, now, expires_at),
                )
        except BaseException:
            for candidate in (temp, target):
                try:
                    candidate.unlink()
                except OSError:
                    pass
            raise
        if self.audit:
            self.audit.record("artifact.stored", "artifact", artifact_id, actor_user_id=user_id, metadata={"sha256": digest, "size": len(content)})
        return self.get(user_id, artifact_id)

    def get(self, user_id: str, artifact_id: str) -> Artifact:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT * FROM artifacts WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
                (artifact_id, user_id),
            ).fetchone()
        if row is None:
            raise NotFoundError("ARTIFACT_NOT_FOUND", "Artifact not found")
        return _artifact(row)

    def list(self, user_id: str) -> list[Artifact]:
        with self.db.read() as connection:
            rows = connection.execute(
                "SELECT * FROM artifacts WHERE user_id = ? AND deleted_at IS NULL ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
        return [_artifact(row) for row in rows]

    def create_download_token(self, user_id: str, artifact_id: str, ttl_seconds: int = 300) -> DownloadToken:
        artifact = self.get(user_id, artifact_id)
        if artifact.expires_at and parse_iso(artifact.expires_at) <= utc_now():
            raise ConflictError("ARTIFACT_EXPIRED", "Artifact has expired")
        expires = int(time.time()) + max(1, ttl_seconds)
        payload = f"{artifact.id}|{user_id}|{expires}"
        return DownloadToken(sign_payload(self.settings.secret_key, payload), expires)

    def read_for_download(self, user_id: str, artifact_id: str, token: str) -> tuple[Artifact, bytes]:
        payload = verify_signed_payload(self.settings.secret_key, token)
        try:
            signed_artifact, signed_user, expires = payload.split("|")
            expires_epoch = int(expires)
        except ValueError as exc:
            raise AuthenticationError("DOWNLOAD_TOKEN_INVALID", "Invalid download token") from exc
        if expires_epoch < int(time.time()):
            raise AuthenticationError("DOWNLOAD_TOKEN_EXPIRED", "Download token expired")
        if signed_user != user_id or signed_artifact != artifact_id:
            raise NotFoundError("ARTIFACT_NOT_FOUND", "Artifact not found")
        artifact = self.get(user_id, artifact_id)
        if artifact.expires_at and parse_iso(artifact.expires_at) <= utc_now():
            raise ConflictError("ARTIFACT_EXPIRED", "Artifact has expired")
        target = ensure_within(self.root, artifact.storage_key)
        if not target.exists():
            raise NotFoundError("ARTIFACT_NOT_FOUND", "Artifact content is missing")
        data = target.read_bytes()
        if hashlib.sha256(data).hexdigest() != artifact.sha256:
            raise ServiceError("ARTIFACT_INTEGRITY_FAILURE", "Artifact hash does not match metadata", 500)
        return artifact, data

    def verify_integrity(self, user_id: str, artifact_id: str) -> bool:
        artifact = self.get(user_id, artifact_id)
        target = ensure_within(self.root, artifact.storage_key)
        if not target.exists():
            return False
        return hashlib.sha256(target.read_bytes()).hexdigest() == artifact.sha256

    def delete(self, user_id: str, artifact_id: str) -> None:
        artifact = self.get(user_id, artifact_id)
        with self.db.transaction() as connection:
            cursor = connection.execute(
                "UPDATE artifacts SET deleted_at = ? WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
                (isoformat(), artifact_id, user_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("ARTIFACT_NOT_FOUND", "Artifact not found")
        try:
            ensure_within(self.root, artifact.storage_key).unlink()
        except OSError:
            pass
        if self.audit:
            self.audit.record("artifact.deleted", "artifact", artifact_id, actor_user_id=user_id)

    def purge_expired(self, now=None) -> int:
        moment = now or utc_now()
        with self.db.read() as connection:
            rows = connection.execute(
                "SELECT * FROM artifacts WHERE deleted_at IS NULL AND expires_at IS NOT NULL AND expires_at < ?",
                (isoformat(moment),),
            ).fetchall()
        purged = 0
        for row in rows:
            with self.db.transaction() as connection:
                cursor = connection.execute(
                    "UPDATE artifacts SET deleted_at = ? WHERE id = ? AND deleted_at IS NULL",
                    (isoformat(moment), row["id"]),
                )
                if cursor.rowcount != 1:
                    continue
            try:
                ensure_within(self.root, row["storage_key"]).unlink()
            except OSError:
                pass
            purged += 1
        return purged
