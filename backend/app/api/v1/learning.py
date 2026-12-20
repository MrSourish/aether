from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.learning.models import HypothesisEvidence, LearningHypothesis, LearningObservation, ProfileVersion
from app.learning.schemas import (
    HypothesisFeedbackRequest,
    HypothesisResponse,
    LearningOverviewResponse,
    ObservationCreateRequest,
    ObservationResponse,
    ProfileVersionResponse,
)
from app.learning.service import PLUEService
from app.models.entities import User
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/learning", tags=["plue-learning"])


@router.get("/overview", response_model=APIResponse[LearningOverviewResponse])
async def get_learning_overview(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[LearningOverviewResponse]:
    service = PLUEService(db)
    data = await service.get_overview(user.id)
    return APIResponse(data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)))


@router.post("/observations", response_model=APIResponse[ObservationResponse], status_code=201)
async def create_observation(
    payload: ObservationCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ObservationResponse]:
    service = PLUEService(db)
    obs = await service.collect_observation(user.id, payload)
    return APIResponse(
        data=ObservationResponse.model_validate(obs),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/observations", response_model=APIResponse[list[ObservationResponse]])
async def list_observations(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[ObservationResponse]]:
    res = await db.execute(
        select(LearningObservation)
        .where(LearningObservation.owner_id == user.id)
        .order_by(LearningObservation.observed_at.desc())
        .limit(50)
    )
    return APIResponse(
        data=[ObservationResponse.model_validate(o) for o in res.scalars().all()],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/hypotheses", response_model=APIResponse[list[HypothesisResponse]])
async def list_hypotheses(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[HypothesisResponse]]:
    res = await db.execute(
        select(LearningHypothesis)
        .where(LearningHypothesis.owner_id == user.id)
        .order_by(LearningHypothesis.latest_observed_at.desc())
    )
    return APIResponse(
        data=[HypothesisResponse.model_validate(h) for h in res.scalars().all()],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/hypotheses/{hypothesis_id}/evidence", response_model=APIResponse[list[dict]])
async def get_hypothesis_evidence(
    hypothesis_id: UUID,
    request: Request,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    res = await db.execute(
        select(HypothesisEvidence).where(HypothesisEvidence.hypothesis_id == hypothesis_id)
    )
    items = [
        {"id": str(e.id), "observation_id": str(e.observation_id), "stance": e.stance}
        for e in res.scalars().all()
    ]
    return APIResponse(data=items, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)))


@router.post("/hypotheses/{hypothesis_id}/review", response_model=APIResponse[HypothesisResponse])
async def review_hypothesis(
    hypothesis_id: UUID,
    payload: HypothesisFeedbackRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[HypothesisResponse]:
    service = PLUEService(db)
    hyp = await service.review_hypothesis(user.id, hypothesis_id, payload)
    return APIResponse(
        data=HypothesisResponse.model_validate(hyp),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/profile/versions", response_model=APIResponse[list[ProfileVersionResponse]])
async def list_profile_versions(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[ProfileVersionResponse]]:
    res = await db.execute(
        select(ProfileVersion)
        .where(ProfileVersion.owner_id == user.id)
        .order_by(ProfileVersion.version_number.desc())
    )
    return APIResponse(
        data=[ProfileVersionResponse.model_validate(v) for v in res.scalars().all()],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/controls/pause", response_model=APIResponse[dict])
async def pause_learning(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    cfg = await PLUEService(db).set_paused(user.id, True)
    return APIResponse(data={"is_paused": cfg.is_paused}, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)))


@router.post("/controls/resume", response_model=APIResponse[dict])
async def resume_learning(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    cfg = await PLUEService(db).set_paused(user.id, False)
    return APIResponse(data={"is_paused": cfg.is_paused}, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)))
