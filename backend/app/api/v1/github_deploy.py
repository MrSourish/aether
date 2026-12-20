import re
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.config import settings
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.deployment.service import deployment_service
from app.github.service import github_service
from app.models.entities import User
from app.repositories.audit_repo import AuditRepository
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(tags=["github-deployment"])
Owner = Annotated[User, Depends(require_role("owner", "admin"))]
Database = Annotated[AsyncSession, Depends(get_db)]


class ConnectRepoRequest(BaseModel):
    repository: str


class CreateBranchRequest(BaseModel):
    branch_name: str


class OpenPRRequest(BaseModel):
    title: str
    description: str
    source_branch: str
    target_branch: str = "main"
    changed_files: list[str]
    test_report: dict


class TriggerDeployRequest(BaseModel):
    service: str
    commit_sha: str
    branch: str = "main"
    mode: str = "manual"
    approved: bool = False


class PublishDraftRequest(BaseModel):
    repository: str = Field(pattern=r"^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$", max_length=180)
    head: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.\-/]*$", max_length=180)
    base: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.\-/]*$", max_length=180)
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=12000)
    approved: bool = False


def publisher_repository(user: User) -> str | None:
    repo = settings.AETHER_GITHUB_REPOSITORY
    if (
        user.id == settings.AETHER_GITHUB_PUBLISHER_ID
        and settings.GITHUB_TOKEN
        and re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repo)
    ):
        return repo
    return None


@router.get("/github/publisher", response_model=APIResponse[dict])
async def github_publisher(user: Owner) -> APIResponse[dict]:
    return APIResponse(data={"repository": publisher_repository(user)})


@router.post("/github/publisher/draft", response_model=APIResponse[dict], status_code=201)
async def publish_draft(
    payload: PublishDraftRequest,
    user: Owner,
    db: Database,
) -> APIResponse[dict]:
    repository = publisher_repository(user)
    if repository is None or payload.repository != repository:
        raise AetherError(
            "PUBLISHER_UNAVAILABLE", "This account cannot publish to that repository.", 403
        )
    if not payload.approved:
        raise AetherError(
            "APPROVAL_REQUIRED", "Review and approve the draft before publishing.", 403
        )
    if payload.head == payload.base or payload.head.lower() in github_service.PROTECTED_BRANCHES:
        raise AetherError("INVALID_HEAD", "Select a feature branch for the draft.", 400)
    try:
        async with httpx.AsyncClient(timeout=12, trust_env=False) as client:
            result = await client.post(
                f"https://api.github.com/repos/{repository}/pulls",
                headers={
                    "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                json={
                    **payload.model_dump(include={"head", "base", "title", "body"}),
                    "draft": True,
                },
            )
        if result.status_code != 201:
            raise AetherError(
                "GITHUB_DRAFT_REJECTED",
                f"GitHub returned HTTP {result.status_code}. Check the branch and repository permissions.",
                502,
            )
        number = int(result.json()["number"])
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        raise AetherError(
            "GITHUB_DRAFT_UNCONFIRMED", "Check GitHub for the draft before retrying.", 502
        ) from exc
    await AuditRepository(db).record(
        action="github.draft_published",
        resource_type="pull_request",
        actor_id=user.id,
        resource_id=str(number),
        details={"repository": repository, "head": payload.head, "base": payload.base},
    )
    return APIResponse(
        data={"number": number, "url": f"https://github.com/{repository}/pull/{number}"}
    )


@router.post("/github/connect", response_model=APIResponse[dict])
async def connect_repo(
    payload: ConnectRepoRequest,
    request: Request,
    _: Owner,
) -> APIResponse[dict]:
    data = github_service.connect_repository(payload.repository)
    return APIResponse(
        data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None))
    )


@router.post("/github/branches", response_model=APIResponse[dict])
async def create_branch(
    payload: CreateBranchRequest,
    request: Request,
    _: Owner,
) -> APIResponse[dict]:
    data = github_service.create_feature_branch(payload.branch_name)
    return APIResponse(
        data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None))
    )


@router.post("/github/pull-requests", response_model=APIResponse[dict], status_code=201)
async def open_pr(
    payload: OpenPRRequest,
    request: Request,
    _: Owner,
) -> APIResponse[dict]:
    pr = github_service.open_pull_request(**payload.model_dump())
    return APIResponse(
        data={
            "id": str(pr.id),
            "title": pr.title,
            "source_branch": pr.source_branch,
            "review_status": pr.review_status,
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/deployments/trigger", response_model=APIResponse[dict], status_code=201)
async def trigger_deployment(
    payload: TriggerDeployRequest,
    request: Request,
    _: Owner,
) -> APIResponse[dict]:
    rec = deployment_service.trigger_deployment(**payload.model_dump())
    return APIResponse(
        data={
            "id": str(rec.id),
            "service": rec.service,
            "status": rec.status,
            "health_ok": rec.health_ok,
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/backups", response_model=APIResponse[dict], status_code=201)
async def create_backup(
    request: Request,
    _: Owner,
) -> APIResponse[dict]:
    rec = deployment_service.create_backup({"database": "postgresql", "status": "snapshot"})
    return APIResponse(
        data={"id": str(rec.id), "size_bytes": rec.size_bytes, "validated": rec.validated},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/backups/{backup_id}/validate-restore", response_model=APIResponse[dict])
async def validate_restore(
    backup_id: UUID,
    request: Request,
    _: Owner,
) -> APIResponse[dict]:
    data = deployment_service.validate_restore(backup_id)
    return APIResponse(
        data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None))
    )
