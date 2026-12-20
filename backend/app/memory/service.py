from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.memory.embeddings import cosine_similarity, generate_embedding
from app.memory.enums import MemoryCategory, MemoryLinkType, MemoryValidityStatus, MemoryVerificationStatus
from app.memory.models import MemoryItem, MemoryLink
from app.memory.repository import MemoryRepository
from app.memory.schemas import (
    ConsolidationReport,
    MemoryLinkCreateRequest,
    MemoryResponse,
    MemoryRetrieveRequest,
    MemoryRetrieveResponse,
    MemoryUpdateRequest,
    RetrievedMemoryItem,
)


class MemoryService:
    """Manages semantic retrieval, editing, linking, consolidation, and export."""

    def __init__(self, session: AsyncSession) -> None:
        self.repo = MemoryRepository(session)

    async def retrieve_context(
        self, owner_id: UUID, payload: MemoryRetrieveRequest
    ) -> MemoryRetrieveResponse:
        query_vec = generate_embedding(payload.query)
        candidates = await self.repo.list_memories(
            owner_id=owner_id,
            validity_status=MemoryValidityStatus.ACTIVE.value,
            limit=200,
        )

        allowed_cats = {c.value for c in payload.categories} if payload.categories else None
        scored: list[tuple[MemoryItem, float, float]] = []

        for mem in candidates:
            if not payload.include_working and mem.category == MemoryCategory.WORKING.value:
                continue
            if allowed_cats and mem.category not in allowed_cats:
                continue

            sim = cosine_similarity(query_vec, mem.embedding)
            ver_boost = 1.05 if mem.verification_status == MemoryVerificationStatus.CONFIRMED.value else 1.0
            composite = (0.55 * sim + 0.20 * mem.importance + 0.15 * mem.confidence + 0.10 * mem.recency_score) * ver_boost
            scored.append((mem, sim, composite))

        scored.sort(key=lambda x: x[2], reverse=True)
        top = scored[: payload.limit]

        now = datetime.now(UTC)
        results: list[RetrievedMemoryItem] = []
        for mem, sim, comp in top:
            mem.last_accessed_at = now
            results.append(
                RetrievedMemoryItem(
                    memory=MemoryResponse.model_validate(mem),
                    similarity_score=round(sim, 4),
                    composite_score=round(comp, 4),
                )
            )

        return MemoryRetrieveResponse(
            query=payload.query,
            total_candidates=len(scored),
            results=results,
        )

    async def update_memory(
        self, owner_id: UUID, memory_id: UUID, payload: MemoryUpdateRequest
    ) -> MemoryItem:
        mem = await self.repo.get_memory(owner_id, memory_id)
        if not mem:
            raise AetherError("MEMORY_NOT_FOUND", "Memory item not found", status_code=404)

        if payload.content is not None:
            mem.content = payload.content
            mem.embedding = generate_embedding(payload.content)
        if payload.category is not None:
            mem.category = payload.category.value
        if payload.importance is not None:
            mem.importance = payload.importance
        if payload.verification_status is not None:
            mem.verification_status = payload.verification_status.value
        if payload.validity_status is not None:
            mem.validity_status = payload.validity_status.value
        return mem

    async def link_memory(
        self, owner_id: UUID, memory_id: UUID, payload: MemoryLinkCreateRequest
    ) -> MemoryLink:
        mem = await self.repo.get_memory(owner_id, memory_id)
        if not mem:
            raise AetherError("MEMORY_NOT_FOUND", "Memory item not found", status_code=404)
        return await self.repo.create_link(
            owner_id=owner_id,
            source_memory_id=memory_id,
            target_type=payload.target_type.value,
            target_id=payload.target_id,
            relation_label=payload.relation_label,
        )

    async def consolidate(self, owner_id: UUID) -> ConsolidationReport:
        """Identify duplicates, related pairs, and working-memory promotion candidates without deleting sources."""
        memories = await self.repo.list_memories(
            owner_id=owner_id,
            validity_status=MemoryValidityStatus.ACTIVE.value,
            limit=200,
        )

        duplicates_found = 0
        related_pairs_found = 0
        promotion_candidates: list[UUID] = []

        for i, m1 in enumerate(memories):
            if m1.category == MemoryCategory.WORKING.value and m1.importance >= 0.7:
                promotion_candidates.append(m1.id)
            for m2 in memories[i + 1 :]:
                sim = cosine_similarity(m1.embedding, m2.embedding)
                if sim >= 0.95:
                    duplicates_found += 1
                elif sim >= 0.65:
                    related_pairs_found += 1
                    await self.repo.create_link(
                        owner_id=owner_id,
                        source_memory_id=m1.id,
                        target_type=MemoryLinkType.RELATED_MEMORY.value,
                        target_id=str(m2.id),
                        relation_label="semantic_overlap",
                    )

        return ConsolidationReport(
            duplicates_found=duplicates_found,
            related_pairs_found=related_pairs_found,
            contradictions_flagged=0,
            long_term_promotion_candidates=promotion_candidates,
        )

    async def export_memories(self, owner_id: UUID) -> list[dict]:
        memories = await self.repo.list_memories(
            owner_id=owner_id,
            validity_status=MemoryValidityStatus.ACTIVE.value,
            limit=500,
        )
        return [MemoryResponse.model_validate(m).model_dump(mode="json") for m in memories]
