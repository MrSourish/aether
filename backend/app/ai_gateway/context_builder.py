from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.intelligence.repository import IntelligenceRepository
from app.memory.schemas import MemoryRetrieveRequest
from app.memory.service import MemoryService


class ContextBuilder:
    """Assembles a bounded, privacy-aware context package from Memory and Intelligence."""

    def __init__(self, session: AsyncSession) -> None:
        self.memory_service = MemoryService(session)
        self.intel_repo = IntelligenceRepository(session)

    async def build_context(
        self,
        owner_id: UUID,
        query: str,
        *,
        memory_limit: int = 5,
        intelligence_limit: int = 5,
    ) -> dict:
        mem_result = await self.memory_service.retrieve_context(
            owner_id,
            MemoryRetrieveRequest(query=query, limit=memory_limit),
        )
        intel_records = await self.intel_repo.list_records(
            owner_id=owner_id,
            query=query,
            limit=intelligence_limit,
        )
        return {
            "query": query,
            "memories": [
                {
                    "category": r.memory.category,
                    "content": r.memory.content,
                    "confidence": r.memory.confidence,
                    "score": r.composite_score,
                }
                for r in mem_result.results
            ],
            "intelligence": [
                {
                    "category": rec.category,
                    "title": rec.title,
                    "description": rec.description,
                    "verification_status": rec.verification_status,
                }
                for rec in intel_records
            ],
        }
