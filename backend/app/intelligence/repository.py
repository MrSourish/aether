from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.intelligence.models import (
    EvidenceSource,
    IntelligenceContradiction,
    IntelligenceHistory,
    IntelligenceRecord,
)


class IntelligenceRepository:
    """Data access layer for intelligence records, evidence, history, and contradictions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_evidence_source(
        self,
        *,
        owner_id: UUID,
        source_type: str,
        raw_content: str,
        source_ref: str | None = None,
        observed_at: datetime | None = None,
        metadata_json: dict | None = None,
    ) -> EvidenceSource:
        src = EvidenceSource(
            owner_id=owner_id,
            source_type=source_type,
            source_ref=source_ref,
            raw_content=raw_content,
            observed_at=observed_at or datetime.now(UTC),
            metadata_json=metadata_json or {},
        )
        self.session.add(src)
        await self.session.flush()
        return src

    async def create_record(self, **kwargs) -> IntelligenceRecord:
        record = IntelligenceRecord(**kwargs)
        self.session.add(record)
        await self.session.flush()
        return record

    async def get_record(self, owner_id: UUID, record_id: UUID) -> IntelligenceRecord | None:
        result = await self.session.execute(
            select(IntelligenceRecord).where(
                IntelligenceRecord.id == record_id,
                IntelligenceRecord.owner_id == owner_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_records(
        self,
        *,
        owner_id: UUID,
        category: str | None = None,
        subcategory: str | None = None,
        verification_status: str | None = None,
        validity_status: str | None = None,
        query: str | None = None,
        sort_by: str = "observed_at",
        sort_desc: bool = True,
        limit: int = 20,
        offset: int = 0,
    ) -> list[IntelligenceRecord]:
        stmt = select(IntelligenceRecord).where(IntelligenceRecord.owner_id == owner_id)
        if category:
            stmt = stmt.where(IntelligenceRecord.category == category)
        if subcategory:
            stmt = stmt.where(IntelligenceRecord.subcategory == subcategory)
        if verification_status:
            stmt = stmt.where(IntelligenceRecord.verification_status == verification_status)
        if validity_status:
            stmt = stmt.where(IntelligenceRecord.validity_status == validity_status)
        if query:
            pattern = f"%{query}%"
            stmt = stmt.where(
                or_(
                    IntelligenceRecord.title.ilike(pattern),
                    IntelligenceRecord.description.ilike(pattern),
                )
            )

        sort_col = getattr(IntelligenceRecord, sort_by, IntelligenceRecord.observed_at)
        stmt = stmt.order_by(sort_col.desc() if sort_desc else sort_col.asc())
        stmt = stmt.limit(limit).offset(offset)

        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_category_and_title(
        self, owner_id: UUID, category: str, title: str
    ) -> IntelligenceRecord | None:
        result = await self.session.execute(
            select(IntelligenceRecord).where(
                IntelligenceRecord.owner_id == owner_id,
                IntelligenceRecord.category == category,
                func.lower(IntelligenceRecord.title) == title.lower(),
                IntelligenceRecord.validity_status == "current",
            )
        )
        return result.scalar_one_or_none()

    async def add_history(
        self,
        *,
        record_id: UUID,
        actor_id: UUID | None,
        change_type: str,
        previous_state: dict,
        new_state: dict,
        reason: str | None = None,
    ) -> IntelligenceHistory:
        entry = IntelligenceHistory(
            record_id=record_id,
            actor_id=actor_id,
            change_type=change_type,
            previous_state=previous_state,
            new_state=new_state,
            reason=reason,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def list_history(self, record_id: UUID) -> list[IntelligenceHistory]:
        result = await self.session.execute(
            select(IntelligenceHistory)
            .where(IntelligenceHistory.record_id == record_id)
            .order_by(IntelligenceHistory.created_at.desc())
        )
        return list(result.scalars().all())

    async def create_contradiction(self, **kwargs) -> IntelligenceContradiction:
        c = IntelligenceContradiction(**kwargs)
        self.session.add(c)
        await self.session.flush()
        return c

    async def get_contradiction(
        self, owner_id: UUID, contradiction_id: UUID
    ) -> IntelligenceContradiction | None:
        result = await self.session.execute(
            select(IntelligenceContradiction).where(
                IntelligenceContradiction.id == contradiction_id,
                IntelligenceContradiction.owner_id == owner_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_contradictions(
        self, owner_id: UUID, status: str | None = None
    ) -> list[IntelligenceContradiction]:
        stmt = select(IntelligenceContradiction).where(IntelligenceContradiction.owner_id == owner_id)
        if status:
            stmt = stmt.where(IntelligenceContradiction.status == status)
        stmt = stmt.order_by(IntelligenceContradiction.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
