from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.learning.models import LearningHypothesis
from app.prediction.models import AnticipatedNeed, PredictionRecord

_PROJECT_NEED_MAP = {
    "ecommerce": ["Hosting Infrastructure", "Payment Integration", "Backup & Recovery", "Order Management"],
    "e-commerce": ["Hosting Infrastructure", "Payment Integration", "Backup & Recovery", "Order Management"],
    "api": ["Authentication", "Rate Limiting", "Monitoring & Backups"],
}


class PPIFEService:
    """Predictive Personal Intelligence and Forecasting Engine (CPU-only, advisory)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def predict_choice(
        self,
        owner_id: UUID,
        *,
        description: str,
        options: list[str],
    ) -> PredictionRecord:
        hyps = (
            await self.session.execute(
                select(LearningHypothesis).where(LearningHypothesis.owner_id == owner_id)
            )
        ).scalars().all()
        evidence = [f"{h.domain}: {h.proposed_interpretation}" for h in hyps]

        # Score options against owner's learned preferences
        best_opt = options[0]
        best_score = 0
        for opt in options:
            score = sum(1 for ev in evidence if any(w in ev.lower() for w in opt.lower().split()))
            if score > best_score:
                best_score = score
                best_opt = opt

        prob = min(0.85, 0.5 + 0.15 * best_score) if evidence else round(1.0 / max(len(options), 1), 2)
        rec = PredictionRecord(
            owner_id=owner_id,
            prediction_type="choice",
            description=description,
            predicted_outcome=best_opt,
            probability=prob,
            confidence_level=0.75 if evidence else 0.35,
            evidence_refs=evidence or ["Limited historical evidence; uniform baseline"],
            assumptions=["Owner preferences remain consistent with prior observations"],
            forecast_horizon="immediate",
        )
        self.session.add(rec)
        await self.session.flush()
        return rec

    async def anticipate_needs(self, owner_id: UUID, *, project_name: str, project_type: str) -> list[AnticipatedNeed]:
        needs_list = _PROJECT_NEED_MAP.get(project_type.lower(), ["Hosting & Backups", "Monitoring"])
        created: list[AnticipatedNeed] = []
        for title in needs_list:
            item = AnticipatedNeed(
                owner_id=owner_id,
                project_name=project_name,
                need_title=title,
                reason=f"Standard dependency for {project_type} projects",
                expected_period="before_launch",
                confidence=0.8,
                dependencies=[project_name],
            )
            self.session.add(item)
            created.append(item)
        await self.session.flush()
        return created

    def forecast_financial(
        self,
        *,
        historical_income: list[float],
        historical_expenses: list[float],
        periods: int = 3,
    ) -> dict:
        if not historical_income or not historical_expenses:
            raise AetherError("INSUFFICIENT_DATA", "Historical income and expenses are required", status_code=400)
        avg_inc = sum(historical_income) / len(historical_income)
        avg_exp = sum(historical_expenses) / len(historical_expenses)
        base_net = round((avg_inc - avg_exp) * periods, 2)
        return {
            "is_estimate": True,
            "periods": periods,
            "base_case_net": base_net,
            "optimistic_net": round((avg_inc * 1.15 - avg_exp * 0.95) * periods, 2),
            "conservative_net": round((avg_inc * 0.85 - avg_exp * 1.10) * periods, 2),
            "assumptions": ["Based on arithmetic mean of provided historical periods"],
        }

    async def predict_goal(
        self,
        owner_id: UUID,
        *,
        goal_title: str,
        completed_milestones: int,
        total_milestones: int,
    ) -> PredictionRecord:
        ratio = completed_milestones / max(total_milestones, 1)
        prob = round(min(0.95, max(0.15, ratio * 0.9 + 0.1)), 2)
        rec = PredictionRecord(
            owner_id=owner_id,
            prediction_type="goal",
            description=f"Completion likelihood for '{goal_title}'",
            predicted_outcome="on_track" if ratio >= 0.5 else "at_risk",
            probability=prob,
            confidence_level=0.7,
            evidence_refs=[f"Completed {completed_milestones}/{total_milestones} milestones"],
            assumptions=["Current pace continues"],
            forecast_horizon="30d",
        )
        self.session.add(rec)
        await self.session.flush()
        return rec

    def detect_risks(self, *, project_name: str, delayed_dependencies: list[str]) -> list[dict]:
        return [
            {
                "project": project_name,
                "risk": f"Delayed dependency: {dep}",
                "impact": "May delay downstream milestone",
                "suggested_action": f"Prioritise or decouple '{dep}'",
            }
            for dep in delayed_dependencies
        ]

    async def record_outcome(
        self, owner_id: UUID, prediction_id: UUID, *, actual_outcome: str
    ) -> PredictionRecord:
        res = await self.session.execute(
            select(PredictionRecord).where(
                PredictionRecord.id == prediction_id,
                PredictionRecord.owner_id == owner_id,
            )
        )
        rec = res.scalar_one_or_none()
        if not rec:
            raise AetherError("PREDICTION_NOT_FOUND", "Prediction record not found", status_code=404)

        rec.actual_outcome = actual_outcome
        matched = 1.0 if rec.predicted_outcome.strip().lower() == actual_outcome.strip().lower() else 0.0
        prob = rec.probability if rec.probability is not None else 0.5
        # Brier score (lower is better; 0.0 = perfect)
        rec.evaluation_score = round((prob - matched) ** 2, 4)
        return rec
