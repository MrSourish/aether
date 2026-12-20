from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.domain_learning.models import KnowledgeConcept, KnowledgeDomain, KnowledgeGap

_DOMAIN_CORE_CONCEPTS = {
    "stock market": [
        "Market Fundamentals",
        "Financial Statements",
        "Company Valuation",
        "Risk Management",
        "Technical Indicators",
    ],
    "software development": [
        "System Architecture",
        "Testing & QA",
        "Security Practices",
    ],
}


class ADLEService:
    """Autonomous Domain Learning and Knowledge Development Engine."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_or_record_domain(self, owner_id: UUID, name: str, description: str = "") -> KnowledgeDomain:
        res = await self.session.execute(
            select(KnowledgeDomain).where(
                KnowledgeDomain.owner_id == owner_id,
                func.lower(KnowledgeDomain.name) == name.strip().lower(),
            )
        )
        domain = res.scalar_one_or_none()
        if not domain:
            domain = KnowledgeDomain(
                owner_id=owner_id,
                name=name.strip(),
                description=description,
                stage="newly_identified",
                query_count=1,
            )
            self.session.add(domain)
            await self.session.flush()
        else:
            domain.query_count += 1
            if domain.query_count >= 2 and domain.stage == "newly_identified":
                domain.stage = "active_learning"
        return domain

    async def detect_gaps(self, owner_id: UUID, domain_id: UUID) -> list[KnowledgeGap]:
        domain = (
            await self.session.execute(
                select(KnowledgeDomain).where(
                    KnowledgeDomain.id == domain_id, KnowledgeDomain.owner_id == owner_id,
                ).with_for_update()
            )
        ).scalar_one_or_none()
        if not domain:
            raise AetherError("DOMAIN_NOT_FOUND", "Knowledge domain not found", status_code=404)

        existing_titles = {
            c.title.lower()
            for c in (
                await self.session.execute(select(KnowledgeConcept).where(
                    KnowledgeConcept.domain_id == domain_id, KnowledgeConcept.owner_id == owner_id,
                ))
            )
            .scalars()
            .all()
        }
        expected = _DOMAIN_CORE_CONCEPTS.get(domain.name.lower(), [])
        known = {row.missing_concept.lower(): row for row in await self.session.scalars(
            select(KnowledgeGap).where(KnowledgeGap.domain_id == domain_id, KnowledgeGap.owner_id == owner_id)
        )}
        gaps: list[KnowledgeGap] = []
        for concept in expected:
            if concept.lower() not in existing_titles:
                current = known.get(concept.lower())
                if current is not None:
                    current.status = "open"
                    gaps.append(current)
                    continue
                gap = KnowledgeGap(
                    owner_id=owner_id,
                    domain_id=domain_id,
                    missing_concept=concept,
                    priority="high",
                    status="open",
                )
                self.session.add(gap)
                gaps.append(gap)
        await self.session.flush()
        return gaps

    async def add_concept(
        self,
        *,
        owner_id: UUID,
        domain_id: UUID,
        topic: str,
        title: str,
        explanation: str,
        source_reference: str | None = None,
        retrieved_at: datetime | None = None,
    ) -> KnowledgeConcept:
        own_domain = await self.session.scalar(select(KnowledgeDomain.id).where(
            KnowledgeDomain.id == domain_id, KnowledgeDomain.owner_id == owner_id,
        ).with_for_update())
        if own_domain is None:
            raise AetherError("DOMAIN_NOT_FOUND", "Knowledge domain not found", status_code=404)
        concept = KnowledgeConcept(
            owner_id=owner_id,
            domain_id=domain_id,
            topic=topic,
            title=title,
            explanation=explanation,
            source_reference=source_reference,
            retrieved_at=retrieved_at or datetime.now(UTC),
        )
        self.session.add(concept)

        # Resolve matching open gaps
        open_gaps = (
            await self.session.execute(
                select(KnowledgeGap).where(
                    KnowledgeGap.domain_id == domain_id,
                    KnowledgeGap.owner_id == owner_id,
                    func.lower(KnowledgeGap.missing_concept) == title.lower(),
                    KnowledgeGap.status == "open",
                )
            )
        ).scalars().all()
        for g in open_gaps:
            g.status = "resolved"

        await self.session.flush()
        return concept

    async def check_freshness(self, owner_id: UUID, domain_id: UUID) -> int:
        domain = (
            await self.session.execute(
                select(KnowledgeDomain).where(KnowledgeDomain.id == domain_id, KnowledgeDomain.owner_id == owner_id)
            )
        ).scalar_one_or_none()
        if not domain:
            raise AetherError("DOMAIN_NOT_FOUND", "Knowledge domain not found", status_code=404)

        cutoff = datetime.now(UTC) - timedelta(days=domain.freshness_days)
        concepts = (
            await self.session.execute(select(KnowledgeConcept).where(
                KnowledgeConcept.domain_id == domain_id, KnowledgeConcept.owner_id == owner_id,
            ))
        ).scalars().all()
        flagged = 0
        for c in concepts:
            ret = c.retrieved_at if c.retrieved_at.tzinfo else c.retrieved_at.replace(tzinfo=UTC)
            if ret < cutoff:
                c.is_outdated = True
                flagged += 1
        return flagged
