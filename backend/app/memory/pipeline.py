from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.memory.embeddings import generate_embedding
from app.memory.enums import MemoryCategory, MemoryValidityStatus, MemoryVerificationStatus
from app.memory.models import MemoryItem
from app.memory.repository import MemoryRepository
from app.memory.schemas import MemoryCaptureRequest, MemoryCaptureResponse, MemoryResponse


class MemoryPipeline:
    """Implements Capture -> Extract -> Classify -> Validate -> Deduplicate -> Store."""

    def __init__(self, session: AsyncSession) -> None:
        self.repo = MemoryRepository(session)

    def extract_units(self, raw_content: str) -> list[str]:
        return [s.strip() for s in raw_content.split(".") if len(s.strip()) > 3]

    def classify_unit(self, text: str, default_category: MemoryCategory | None) -> MemoryCategory:
        if default_category:
            return default_category
        low = text.lower()
        if any(k in low for k in ("relative", "family", "friend", "colleague", "brother", "sister", "parents", "met")):
            return MemoryCategory.RELATIONSHIP
        if any(k in low for k in ("favourite", "favorite", "prefer", "like", "love", "enjoy")):
            return MemoryCategory.PREFERENCE
        if any(k in low for k in ("today", "yesterday", "attack", "news", "happened", "event")):
            return MemoryCategory.EPISODIC
        if any(k in low for k in ("goal", "plan", "aim")):
            return MemoryCategory.GOAL
        return MemoryCategory.SEMANTIC

    async def capture_and_store(self, owner_id: UUID, payload: MemoryCaptureRequest) -> MemoryCaptureResponse:
        source = await self.repo.create_source(
            owner_id=owner_id,
            source_type=payload.source_type.value,
            source_ref=payload.source_ref,
            raw_content=payload.raw_content,
            captured_at=payload.captured_at or datetime.now(UTC),
        )

        units = self.extract_units(payload.raw_content)
        stored: list[MemoryItem] = []
        duplicates_skipped = 0

        for unit in units:
            if await self.repo.find_exact_duplicate(owner_id, unit):
                duplicates_skipped += 1
                continue

            category = self.classify_unit(unit, payload.category)
            embedding = generate_embedding(unit)
            item = await self.repo.create_memory(
                owner_id=owner_id,
                category=category.value,
                content=unit,
                source_id=source.id,
                source_reference=payload.source_ref or payload.source_type.value,
                supporting_evidence=unit,
                confidence=0.8 if payload.source_type.value == "user_entry" else 0.7,
                importance=payload.importance,
                recency_score=1.0,
                verification_status=MemoryVerificationStatus.CONFIRMED.value
                if payload.source_type.value == "user_entry"
                else MemoryVerificationStatus.INFERRED.value,
                validity_status=MemoryValidityStatus.ACTIVE.value,
                embedding=embedding,
            )
            stored.append(item)

        return MemoryCaptureResponse(
            source_id=source.id,
            stored_count=len(stored),
            duplicates_skipped=duplicates_skipped,
            memories=[MemoryResponse.model_validate(m) for m in stored],
        )
