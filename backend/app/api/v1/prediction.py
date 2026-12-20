from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.entities import User
from app.prediction.models import PredictionRecord
from app.prediction.service import PPIFEService
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/predictions", tags=["ppife-prediction"])


class ChoicePredictRequest(BaseModel):
    description: str
    options: list[str]


class NeedAnticipateRequest(BaseModel):
    project_name: str
    project_type: str


class FinancialForecastRequest(BaseModel):
    historical_income: list[float]
    historical_expenses: list[float]
    periods: int = 3


class GoalPredictRequest(BaseModel):
    goal_title: str
    completed_milestones: int
    total_milestones: int


class RiskDetectRequest(BaseModel):
    project_name: str
    delayed_dependencies: list[str]


class OutcomeRecordRequest(BaseModel):
    actual_outcome: str


class PredictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    prediction_type: str
    description: str
    predicted_outcome: str
    probability: float | None = None
    confidence_level: float
    evidence_refs: list
    assumptions: list
    actual_outcome: str | None = None
    evaluation_score: float | None = None


@router.post("/choice", response_model=APIResponse[PredictionResponse], status_code=201)
async def predict_choice(
    payload: ChoicePredictRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[PredictionResponse]:
    rec = await PPIFEService(db).predict_choice(user.id, description=payload.description, options=payload.options)
    return APIResponse(
        data=PredictionResponse.model_validate(rec),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/needs", response_model=APIResponse[list[dict]], status_code=201)
async def anticipate_needs(
    payload: NeedAnticipateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    needs = await PPIFEService(db).anticipate_needs(user.id, project_name=payload.project_name, project_type=payload.project_type)
    return APIResponse(
        data=[{"id": str(n.id), "need_title": n.need_title, "reason": n.reason} for n in needs],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/financial", response_model=APIResponse[dict])
async def forecast_financial(
    payload: FinancialForecastRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    data = PPIFEService(db).forecast_financial(
        historical_income=payload.historical_income,
        historical_expenses=payload.historical_expenses,
        periods=payload.periods,
    )
    return APIResponse(data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)))


@router.post("/goal", response_model=APIResponse[PredictionResponse], status_code=201)
async def predict_goal(
    payload: GoalPredictRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[PredictionResponse]:
    rec = await PPIFEService(db).predict_goal(
        user.id,
        goal_title=payload.goal_title,
        completed_milestones=payload.completed_milestones,
        total_milestones=payload.total_milestones,
    )
    return APIResponse(
        data=PredictionResponse.model_validate(rec),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/risks", response_model=APIResponse[list[dict]])
async def detect_risks(
    payload: RiskDetectRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    data = PPIFEService(db).detect_risks(
        project_name=payload.project_name,
        delayed_dependencies=payload.delayed_dependencies,
    )
    return APIResponse(data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)))


@router.post("/{prediction_id}/outcome", response_model=APIResponse[PredictionResponse])
async def record_outcome(
    prediction_id: UUID,
    payload: OutcomeRecordRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[PredictionResponse]:
    rec = await PPIFEService(db).record_outcome(user.id, prediction_id, actual_outcome=payload.actual_outcome)
    return APIResponse(
        data=PredictionResponse.model_validate(rec),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/history", response_model=APIResponse[list[PredictionResponse]])
async def list_predictions(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[PredictionResponse]]:
    res = await db.execute(
        select(PredictionRecord)
        .where(PredictionRecord.owner_id == user.id)
        .order_by(PredictionRecord.created_at.desc())
        .limit(50)
    )
    return APIResponse(
        data=[PredictionResponse.model_validate(r) for r in res.scalars().all()],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
