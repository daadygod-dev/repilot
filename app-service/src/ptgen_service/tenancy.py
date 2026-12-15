"""Projects and tenant ownership rules."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .audit import AuditService
from .db import Database
from .errors import NotFoundError, ValidationError
from .util import isoformat, new_id

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
NAME_MAX = 200
DESCRIPTION_MAX = 2000


@dataclass(frozen=True)
class Project:
    id: str
    user_id: str
    name: str
    description: str
    created_at: str
    updated_at: str


def _clean_name(name: str) -> str:
    if not isinstance(name, str):
        raise ValidationError("PROJECT_NAME_INVALID", "Project name must be text")
    value = name.strip()
    if not 1 <= len(value) <= NAME_MAX or _CONTROL.search(value):
        raise ValidationError("PROJECT_NAME_INVALID", f"Project name must be 1-{NAME_MAX} printable characters")
    return value


def _clean_description(description: str) -> str:
    if not isinstance(description, str) or len(description) > DESCRIPTION_MAX or _CONTROL.search(description):
        raise ValidationError("PROJECT_DESCRIPTION_INVALID", f"Description must be at most {DESCRIPTION_MAX} printable characters")
    return description


class ProjectService:
    def __init__(self, database: Database, audit: AuditService | None = None) -> None:
        self.db = database
        self.audit = audit

    def create(self, user_id: str, name: str, description: str = "") -> Project:
        clean_name = _clean_name(name)
        clean_description = _clean_description(description)
        project_id = new_id("prj")
        now = isoformat()
        with self.db.transaction() as connection:
            connection.execute(
                "INSERT INTO projects(id, user_id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (project_id, user_id, clean_name, clean_description, now, now),
            )
        if self.audit:
            self.audit.record("project.created", "project", project_id, actor_user_id=user_id)
        return Project(project_id, user_id, clean_name, clean_description, now, now)

    def list(self, user_id: str) -> list[Project]:
        with self.db.read() as connection:
            rows = connection.execute(
                "SELECT * FROM projects WHERE user_id = ? AND deleted_at IS NULL ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
        return [Project(row["id"], row["user_id"], row["name"], row["description"], row["created_at"], row["updated_at"]) for row in rows]

    def get(self, user_id: str, project_id: str) -> Project:
        """Owner-scoped. Another user's project is indistinguishable from missing."""
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT * FROM projects WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
                (project_id, user_id),
            ).fetchone()
        if row is None:
            raise NotFoundError("PROJECT_NOT_FOUND", "Project not found")
        return Project(row["id"], row["user_id"], row["name"], row["description"], row["created_at"], row["updated_at"])

    def delete(self, user_id: str, project_id: str) -> None:
        with self.db.transaction() as connection:
            cursor = connection.execute(
                "UPDATE projects SET deleted_at = ?, updated_at = ? WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
                (isoformat(), isoformat(), project_id, user_id),
            )
            if cursor.rowcount != 1:
                raise NotFoundError("PROJECT_NOT_FOUND", "Project not found")
        if self.audit:
            self.audit.record("project.deleted", "project", project_id, actor_user_id=user_id)
