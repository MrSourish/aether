from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.memory.models import MemoryItem, MemoryLink, MemorySource


class MemoryRepository:
    """Data access layer for memory sources, items, and relationship links."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_source(
        self,
        *,
        owner_id: UUID,
        source_type: str,
        raw_content: str,
        source_ref: str | None = None,
        captured_at: datetime | None = None,
    ) -> MemorySource:
        src = MemorySource(
            owner_id=owner_id,
            source_type=source_type,
            source_ref=source_ref,
            raw_content=raw_content,
            captured_at=captured_at or datetime.now(UTC),
        )
        self.session.add(src)
        await self.session.flush()
        return src

    async def create_memory(self, **kwargs) -> MemoryItem:
        item = MemoryItem(**kwargs)
        self.session.add(item)
        await self.session.flush()
        return item

    async def get_memory(self, owner_id: UUID, memory_id: UUID) -> MemoryItem | None:
        res = await self.session.execute(
            select(MemoryItem).where(MemoryItem.id == memory_id, MemoryItem.owner_id == owner_id)
        )
        return res.scalar_one_or_none()

    async def find_exact_duplicate(self, owner_id: UUID, content: str) -> MemoryItem | None:
        res = await self.session.execute(
            select(MemoryItem).where(
                MemoryItem.owner_id == owner_id,
                func.lower(MemoryItem.content) == content.strip().lower(),
                MemoryItem.validity_status == "active",
            )
        )
        return res.scalar_one_or_none()

    async def list_memories(
        self,
        *,
        owner_id: UUID,
        category: str | None = None,
        validity_status: str | None = "active",
        query: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[MemoryItem]:
        stmt = select(MemoryItem).where(MemoryItem.owner_id == owner_id)
        if category:
            stmt = stmt.where(MemoryItem.category == category)
        if validity_status:
            stmt = stmt.where(MemoryItem.validity_status == validity_status)
        if query:
            stmt = stmt.where(MemoryItem.content.ilike(f"%{query}%"))
        stmt = stmt.order_by(MemoryItem.created_at.desc()).limit(limit).offset(offset)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def create_link(self, **kwargs) -> MemoryLink:
        link = MemoryLink(**kwargs)
        self.session.add(link)
        await self.session.flush()
        return link

    async def list_links(self, owner_id: UUID, memory_id: UUID) -> list[MemoryLink]:
        res = await self.session.execute(
            select(MemoryLink).where(
                MemoryLink.owner_id == owner_id,
                MemoryLink.source_memory_id == memory_id,
            )
        )
        return list(res.scalars().all())

    async def delete_link(self, owner_id: UUID, link_id: UUID) -> bool:
        res = await self.session.execute(
            select(MemoryLink).where(MemoryLink.id == link_id, MemoryLink.owner_id == owner_id)
        )
        link = res.scalar_one_or_none()
        if not link:
            return False
        await self.session.delete(link)
        await self.session.flush()
        return True
