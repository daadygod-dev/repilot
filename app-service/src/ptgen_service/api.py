"""FastAPI application: routes, dependencies, middleware, and error handling."""
from __future__ import annotations

import logging
import time
from typing import Literal

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .auth import SessionInfo, User, require_admin, require_verified
from .errors import AuthorizationError, RateLimitError, ServiceError
from .observability import log_event
from .security import constant_time_equal
from .services import Services
from .util import new_id

SERVICE_VERSION = "0.1.0"


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class RegisterIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)


class ProjectIn(BaseModel):
    name: str = Field(max_length=200)
    description: str = Field(default="", max_length=2000)


class JobIn(BaseModel):
    request_text: str = Field(max_length=100_000)
    output_format: Literal["pkt", "pka"]
    project_id: str | None = None


class TokenIn(BaseModel):
    token: str = Field(max_length=512)


class EmailIn(BaseModel):
    email: str = Field(max_length=254)


class PasswordResetIn(BaseModel):
    token: str = Field(max_length=512)
    new_password: str = Field(max_length=1024)


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------

def get_services(request: Request) -> Services:
    return request.app.state.services


def get_session(request: Request, services: Services = Depends(get_services)) -> SessionInfo:
    return services.auth.authenticate(request.cookies.get(services.settings.cookie_name))


def get_user(session: SessionInfo = Depends(get_session)) -> User:
    return session.user


def csrf_guard(request: Request, session: SessionInfo = Depends(get_session)) -> None:
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        supplied = request.headers.get("X-CSRF-Token")
        if not supplied or not constant_time_equal(supplied, session.csrf_token):
            raise AuthorizationError("CSRF_INVALID", "Missing or invalid CSRF token")


def admin_user(user: User = Depends(get_user)) -> User:
    require_admin(user)
    return user


def _rate_limit(bucket: str, limit_attr: str, window_attr: str):
    def dependency(request: Request, services: Services = Depends(get_services)) -> None:
        client = request.client.host if request.client else "unknown"
        retry = services.rate_limiter.hit(
            f"{bucket}:{client}",
            getattr(services.settings, limit_attr),
            getattr(services.settings, window_attr),
        )
        if retry is not None:
            raise RateLimitError(retry)

    return dependency


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------

def _user(user: User) -> dict:
    return {"id": user.id, "email": user.email, "role": user.role, "email_verified": user.email_verified, "status": user.status}


def _project(project) -> dict:
    return {"id": project.id, "name": project.name, "description": project.description, "created_at": project.created_at, "updated_at": project.updated_at}


def _job(job) -> dict:
    return {
        "id": job.id,
        "project_id": job.project_id,
        "output_format": job.output_format,
        "status": job.status,
        "ir_version": job.ir_version,
        "kb_version": job.kb_version,
        "core_version": job.core_version,
        "reservation_id": job.reservation_id,
        "validation_report": job.validation_report,
        "failure_code": job.failure_code,
        "failure_message": job.failure_message,
        "attempts": job.attempts,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
    }


def _artifact(artifact) -> dict:
    return {
        "id": artifact.id,
        "job_id": artifact.job_id,
        "filename": artifact.filename,
        "content_type": artifact.content_type,
        "sha256": artifact.sha256,
        "size_bytes": artifact.size_bytes,
        "created_at": artifact.created_at,
        "expires_at": artifact.expires_at,
    }


def _ledger(entry) -> dict:
    return {
        "entry_id": entry.entry_id,
        "type": entry.type,
        "amount": entry.amount,
        "balance_after": entry.balance_after,
        "reservation_id": entry.reservation_id,
        "job_id": entry.job_id,
        "period_id": entry.period_id,
        "created_at": entry.created_at,
    }


def _set_session_cookie(response: Response, services: Services, session: SessionInfo) -> None:
    response.set_cookie(
        key=services.settings.cookie_name,
        value=session.token,
        max_age=services.settings.session_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=services.settings.cookie_secure,
        path="/",
    )


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

def create_app(services: Services) -> FastAPI:
    app = FastAPI(title="ptgen service", version=SERVICE_VERSION)
    app.state.services = services
    logger = logging.getLogger("ptgen_service")

    # -- middleware -------------------------------------------------------
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        correlation_id = request.headers.get("X-Request-ID") or new_id("corr")
        request.state.correlation_id = correlation_id
        length = request.headers.get("content-length")
        if length:
            try:
                too_large = int(length) > services.settings.max_request_bytes
            except ValueError:
                too_large = True
            if too_large:
                return JSONResponse(
                    status_code=413,
                    content={"error": {"code": "REQUEST_TOO_LARGE", "message": "Request body exceeds the limit", "details": {}}},
                    headers={"X-Request-ID": correlation_id},
                )
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = correlation_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/auth"):
            response.headers["Cache-Control"] = "no-store"
        log_event(
            "http.request",
            correlation_id=correlation_id,
            details={
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            },
            logger=logger,
        )
        return response

    # -- error handlers ---------------------------------------------------
    @app.exception_handler(ServiceError)
    async def service_error_handler(request: Request, exc: ServiceError):
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_dict(),
            headers={"X-Request-ID": getattr(request.state, "correlation_id", "")},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        fields = [
            {"path": "/".join(str(part) for part in error["loc"]), "message": error["msg"], "type": error["type"]}
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "REQUEST_INVALID", "message": "Request validation failed", "details": {"fields": fields}}},
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception):
        log_event(
            "http.unhandled",
            correlation_id=getattr(request.state, "correlation_id", None),
            details={"exception": type(exc).__name__},
            level=logging.ERROR,
            logger=logger,
        )
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_ERROR", "message": "Internal error", "details": {}}},
        )

    # -- health -----------------------------------------------------------
    @app.get("/health/live")
    def health_live() -> dict:
        return {"status": "ok", "version": SERVICE_VERSION}

    @app.get("/health/ready")
    def health_ready(services_dep: Services = Depends(get_services)) -> dict:
        state = services_dep.health.readiness()
        if not state["ready"]:
            raise ServiceError("NOT_READY", "Service is not ready", 503, state)
        return state

    # -- auth -------------------------------------------------------------
    @app.post("/auth/register", status_code=201, dependencies=[Depends(_rate_limit("auth.register", "login_rate_limit", "login_rate_window_seconds"))])
    def register(payload: RegisterIn, services_dep: Services = Depends(get_services)) -> dict:
        user = services_dep.auth.register(payload.email, payload.password)
        services_dep.provision_user(user.id)
        return {"user": _user(user)}

    @app.post("/auth/login", dependencies=[Depends(_rate_limit("auth.login", "login_rate_limit", "login_rate_window_seconds"))])
    def login(payload: LoginIn, response: Response, services_dep: Services = Depends(get_services)) -> dict:
        # Per-account bucket in addition to the per-IP dependency above.
        retry = services_dep.rate_limiter.hit(
            f"auth.login.email:{payload.email.strip().lower()}",
            services_dep.settings.login_rate_limit,
            services_dep.settings.login_rate_window_seconds,
        )
        if retry is not None:
            raise RateLimitError(retry)
        session = services_dep.auth.login(payload.email, payload.password)
        _set_session_cookie(response, services_dep, session)
        return session.public()

    @app.post("/auth/logout", status_code=204, dependencies=[Depends(csrf_guard)])
    def logout(response: Response, session: SessionInfo = Depends(get_session), services_dep: Services = Depends(get_services)):
        services_dep.auth.logout(session.token)
        response.delete_cookie(services_dep.settings.cookie_name, path="/")
        response.status_code = 204
        return response

    @app.get("/auth/me")
    def me(user: User = Depends(get_user)) -> dict:
        return {"user": _user(user)}

    @app.post("/auth/verify-email")
    def verify_email(payload: TokenIn, services_dep: Services = Depends(get_services)) -> dict:
        user = services_dep.auth.verify_email(payload.token)
        return {"user": _user(user)}

    @app.post("/auth/password-reset/request", status_code=202)
    def password_reset_request(payload: EmailIn, services_dep: Services = Depends(get_services)) -> dict:
        services_dep.auth.request_password_reset(payload.email)
        return {"accepted": True}

    @app.post("/auth/password-reset/confirm")
    def password_reset_confirm(payload: PasswordResetIn, services_dep: Services = Depends(get_services)) -> dict:
        user = services_dep.auth.reset_password(payload.token, payload.new_password)
        return {"user": _user(user)}

    # -- projects ---------------------------------------------------------
    @app.post("/projects", status_code=201, dependencies=[Depends(csrf_guard)])
    def create_project(payload: ProjectIn, user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"project": _project(services_dep.projects.create(user.id, payload.name, payload.description))}

    @app.get("/projects")
    def list_projects(user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"projects": [_project(project) for project in services_dep.projects.list(user.id)]}

    @app.get("/projects/{project_id}")
    def get_project(project_id: str, user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"project": _project(services_dep.projects.get(user.id, project_id))}

    @app.delete("/projects/{project_id}", status_code=204, dependencies=[Depends(csrf_guard)])
    def delete_project(project_id: str, user: User = Depends(get_user), services_dep: Services = Depends(get_services)):
        services_dep.projects.delete(user.id, project_id)
        return Response(status_code=204)

    # -- jobs -------------------------------------------------------------
    @app.post("/jobs", status_code=201, dependencies=[Depends(csrf_guard)])
    def create_job(
        payload: JobIn,
        idempotency_key: str = Header(alias="Idempotency-Key"),
        user: User = Depends(get_user),
        services_dep: Services = Depends(get_services),
    ) -> dict:
        require_verified(user)
        job = services_dep.jobs.create(user.id, payload.request_text, payload.output_format, idempotency_key, payload.project_id)
        return {"job": _job(job)}

    @app.get("/jobs")
    def list_jobs(user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"jobs": [_job(job) for job in services_dep.jobs.list(user.id)]}

    @app.get("/jobs/{job_id}")
    def get_job(job_id: str, user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"job": _job(services_dep.jobs.get(user.id, job_id))}

    @app.post("/jobs/{job_id}/cancel", dependencies=[Depends(csrf_guard)])
    def cancel_job(job_id: str, user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"job": _job(services_dep.jobs.cancel(user.id, job_id))}

    # -- usage ------------------------------------------------------------
    @app.get("/usage/balance")
    def usage_balance(user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        balance = services_dep.credits.balance(user.id)
        return {"balance": balance.balance, "active_holds": balance.active_holds, "period_id": balance.period_id}

    @app.get("/usage/ledger")
    def usage_ledger(limit: int = 100, user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"entries": [_ledger(entry) for entry in services_dep.credits.ledger(user.id, limit)]}

    # -- artifacts --------------------------------------------------------
    @app.get("/artifacts")
    def list_artifacts(user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"artifacts": [_artifact(item) for item in services_dep.artifacts.list(user.id)]}

    @app.post("/artifacts/{artifact_id}/download-token", dependencies=[Depends(csrf_guard)])
    def artifact_download_token(artifact_id: str, user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> dict:
        token = services_dep.artifacts.create_download_token(user.id, artifact_id, services_dep.settings.download_token_ttl_seconds)
        return {"token": token.token, "expires_at_epoch": token.expires_at_epoch}

    @app.get("/artifacts/{artifact_id}/download")
    def artifact_download(artifact_id: str, token: str, user: User = Depends(get_user), services_dep: Services = Depends(get_services)) -> Response:
        artifact, data = services_dep.artifacts.read_for_download(user.id, artifact_id, token)
        return Response(
            content=data,
            media_type=artifact.content_type,
            headers={
                "Content-Disposition": f'attachment; filename="{artifact.filename}"',
                "X-Artifact-SHA256": artifact.sha256,
                "Cache-Control": "no-store",
            },
        )

    # -- admin -------------------------------------------------------------
    @app.post("/admin/users/{user_id}/suspend", dependencies=[Depends(csrf_guard)])
    def admin_suspend(user_id: str, admin: User = Depends(admin_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"user": _user(services_dep.auth.suspend_user(admin, user_id))}

    @app.post("/admin/users/{user_id}/reactivate", dependencies=[Depends(csrf_guard)])
    def admin_reactivate(user_id: str, admin: User = Depends(admin_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"user": _user(services_dep.auth.reactivate_user(admin, user_id))}

    @app.get("/admin/audit")
    def admin_audit(limit: int = 100, admin: User = Depends(admin_user), services_dep: Services = Depends(get_services)) -> dict:
        return {"events": services_dep.audit.list_recent(limit)}

    return app
