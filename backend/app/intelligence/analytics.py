from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.intelligence.enums import ContradictionStatus, IntelligenceCategory, ValidityStatus
from app.intelligence.models import IntelligenceContradiction, IntelligenceRecord
from app.intelligence.schemas import AnalyticsSummaryResponse


class IntelligenceAnalyticsService:
    """Computes evidence-backed analytics from stored intelligence records."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_summary(self, owner_id: UUID) -> AnalyticsSummaryResponse:
        records_res = await self.session.execute(
            select(IntelligenceRecord).where(
                IntelligenceRecord.owner_id == owner_id,
                IntelligenceRecord.validity_status == ValidityStatus.CURRENT.value,
            )
        )
        records = list(records_res.scalars().all())

        by_category: dict[str, int] = {}
        by_verification: dict[str, int] = {}
        active_goals = 0
        prof_interests = 0
        pers_interests = 0

        for r in records:
            by_category[r.category] = by_category.get(r.category, 0) + 1
            by_verification[r.verification_status] = by_verification.get(r.verification_status, 0) + 1
            if r.category == IntelligenceCategory.GOALS.value and r.subcategory != "completed_goals":
                active_goals += 1
            if r.category == IntelligenceCategory.INTERESTS.value:
                if "professional" in r.subcategory:
                    prof_interests += 1
                else:
                    pers_interests += 1

        contradictions_res = await self.session.execute(
            select(func.count(IntelligenceContradiction.id)).where(
                IntelligenceContradiction.owner_id == owner_id,
                IntelligenceContradiction.status == ContradictionStatus.OPEN.value,
            )
        )
        open_contradictions = contradictions_res.scalar_one()

        return AnalyticsSummaryResponse(
            total_records=len(records),
            by_category=by_category,
            by_verification_status=by_verification,
            active_goals_count=active_goals,
            open_contradictions_count=open_contradictions,
            professional_vs_personal_interests={
                "professional": prof_interests,
                "personal": pers_interests,
            },
        )
