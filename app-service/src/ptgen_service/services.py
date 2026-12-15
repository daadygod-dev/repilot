"""Service container wiring the database, domain services, and shared helpers."""
from __future__ import annotations

from dataclasses import dataclass

from .artifacts import ArtifactService
from .audit import AuditService
from .auth import AuthService
from .config import Settings
from .corebridge import core_version, knowledge_base_version
from .credits import CreditService
from .db import Database
from .entitlements import EntitlementService, PlanDefinition
from .jobs import JobService
from .observability import HealthRegistry
from .ratelimit import RateLimiter
from .tenancy import ProjectService


@dataclass
class Services:
    settings: Settings
    db: Database
    auth: AuthService
    projects: ProjectService
    entitlements: EntitlementService
    credits: CreditService
    jobs: JobService
    artifacts: ArtifactService
    audit: AuditService
    rate_limiter: RateLimiter
    health: HealthRegistry

    def provision_user(self, user_id: str):
        return self.entitlements.provision_user(user_id, self.credits)


def build_services(settings: Settings, plans: list[PlanDefinition] | None = None, migrate: bool = True) -> Services:
    database = Database(
        settings.database_url or settings.database_path,
        pool_size=settings.db_pool_size,
        pool_timeout=settings.db_pool_timeout_seconds,
    )
    if migrate:
        database.migrate()
    audit = AuditService(database)
    auth = AuthService(database, settings, audit)
    projects = ProjectService(database, audit)
    entitlements = EntitlementService(database, audit)
    if plans:
        entitlements.install_plans(plans)
    credits = CreditService(database, audit)
    artifacts = ArtifactService(database, settings, audit)
    jobs = JobService(
        database,
        entitlements,
        credits,
        settings,
        artifacts=artifacts,
        audit=audit,
        kb_version=knowledge_base_version(),
        core_version=core_version(),
    )
    rate_limiter = RateLimiter(database)
    health = HealthRegistry()
    health.register("database", lambda: database.schema_version() is not None)
    return Services(settings, database, auth, projects, entitlements, credits, jobs, artifacts, audit, rate_limiter, health)
