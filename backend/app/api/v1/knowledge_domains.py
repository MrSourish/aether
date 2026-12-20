from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.models.entities import User
from app.models.platform import BusinessEntity, CrossDomainLink, KnowledgeEntry
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(tags=["knowledge-domains"])

CATEGORY_KEYWORDS: dict[tuple[str, str], tuple[str, ...]] = {
    ("personal", "family"): ("family", "mom", "dad", "sister", "brother", "wife", "husband", "parent"),
    ("personal", "friends"): ("friend", "buddy", "hangout", "meetup"),
    ("personal", "ideas"): ("idea", "brainstorm", "thought", "concept"),
    ("personal", "memories"): ("memory", "remember", "childhood", "past", "old"),
    ("personal", "tasks"): ("task", "todo", "chore", "personal"),
    ("personal", "goals"): ("goal", "target", "milestone"),
    ("personal", "plans"): ("plan", "schedule", "weekend", "vacation", "busy"),
    ("personal", "dreams"): ("dream", "aspiration", "vision"),
    ("personal", "profile"): ("like", "dislike", "habit", "preference", "behavior"),
    ("professional", "businesses"): ("business", "company", "startup", "venture", "department"),
    ("professional", "plans"): ("roadmap", "strategy", "business plan"),
    ("professional", "objectives"): ("okr", "kpi", "objective"),
    ("professional", "marketing"): ("marketing", "campaign", "ads", "audience", "brand"),
    ("professional", "competitors"): ("competitor", "rival", "market"),
    ("professional", "side_hustles"): ("side hustle", "freelance", "gig"),
    ("professional", "appointments"): ("appointment", "meeting", "client", "call"),
}


class KnowledgeEntryCreate(BaseModel):
    domain: str = Field(pattern="^(personal|professional)$")
    category: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    metadata_json: dict = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


class CrossDomainLinkCreate(BaseModel):
    source_entry_id: UUID
    target_entry_id: UUID
    link_type: str = Field(min_length=1, max_length=64)
    notes: str | None = None


class IntentQueryRequest(BaseModel):
    query: str = Field(min_length=1)


class BusinessCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    business_type: str = Field(min_length=1, max_length=128)
    departments: list[str] = Field(default_factory=list)
    metadata_json: dict = Field(default_factory=dict)


@router.post("/knowledge/entries", response_model=APIResponse[dict], status_code=201)
async def create_knowledge_entry(
    payload: KnowledgeEntryCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    entry = KnowledgeEntry(
        user_id=user.id,
        domain=payload.domain,
        category=payload.category,
        title=payload.title,
        content=payload.content,
        metadata_json=payload.metadata_json,
        tags=payload.tags,
    )
    db.add(entry)
    await db.flush()
    return APIResponse(
        data={"id": str(entry.id), "domain": entry.domain, "category": entry.category, "title": entry.title},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/knowledge/entries", response_model=APIResponse[list[dict]])
async def list_knowledge_entries(
    request: Request,
    domain: str | None = Query(default=None, pattern="^(personal|professional)$"),
    category: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    stmt = select(KnowledgeEntry).where(KnowledgeEntry.user_id == user.id)
    if domain:
        stmt = stmt.where(KnowledgeEntry.domain == domain)
    if category:
        stmt = stmt.where(KnowledgeEntry.category == category)
    result = await db.execute(stmt.order_by(KnowledgeEntry.created_at.desc()))
    items = [
        {
            "id": str(e.id),
            "domain": e.domain,
            "category": e.category,
            "title": e.title,
            "content": e.content,
            "tags": e.tags,
        }
        for e in result.scalars().all()
    ]
    return APIResponse(
        data=items,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/knowledge/links", response_model=APIResponse[dict], status_code=201)
async def create_cross_domain_link(
    payload: CrossDomainLinkCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    src = await db.get(KnowledgeEntry, payload.source_entry_id)
    tgt = await db.get(KnowledgeEntry, payload.target_entry_id)
    if not src or not tgt or src.user_id != user.id or tgt.user_id != user.id:
        raise AetherError("NOT_FOUND", "Source or target entry not found", status_code=404)

    link = CrossDomainLink(
        user_id=user.id,
        source_entry_id=src.id,
        target_entry_id=tgt.id,
        link_type=payload.link_type,
        notes=payload.notes,
    )
    db.add(link)
    await db.flush()
    return APIResponse(
        data={"id": str(link.id), "link_type": link.link_type},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/knowledge/query", response_model=APIResponse[dict])
async def intent_routed_query(
    payload: IntentQueryRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    q_lower = payload.query.lower()
    matched_targets = [
        (domain, cat)
        for (domain, cat), words in CATEGORY_KEYWORDS.items()
        if any(w in q_lower for w in words)
    ]

    stmt = select(KnowledgeEntry).where(KnowledgeEntry.user_id == user.id)
    if matched_targets:
        conditions = [
            (KnowledgeEntry.domain == d) & (KnowledgeEntry.category == c)
            for d, c in matched_targets
        ]
        stmt = stmt.where(or_(*conditions))

    result = await db.execute(stmt.order_by(KnowledgeEntry.created_at.desc()).limit(20))
    entries = result.scalars().all()
    entry_ids = [e.id for e in entries]

    links_data: list[dict] = []
    if entry_ids:
        link_stmt = select(CrossDomainLink).where(
            CrossDomainLink.user_id == user.id,
            or_(
                CrossDomainLink.source_entry_id.in_(entry_ids),
                CrossDomainLink.target_entry_id.in_(entry_ids),
            ),
        )
        link_res = await db.execute(link_stmt)
        links_data = [
            {
                "id": str(lk.id),
                "source_entry_id": str(lk.source_entry_id),
                "target_entry_id": str(lk.target_entry_id),
                "link_type": lk.link_type,
                "notes": lk.notes,
            }
            for lk in link_res.scalars().all()
        ]

    return APIResponse(
        data={
            "routed_shards": [{"domain": d, "category": c} for d, c in matched_targets],
            "entries": [
                {
                    "id": str(e.id),
                    "domain": e.domain,
                    "category": e.category,
                    "title": e.title,
                    "content": e.content,
                }
                for e in entries
            ],
            "cross_domain_links": links_data,
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/businesses", response_model=APIResponse[dict], status_code=201)
async def create_business(
    payload: BusinessCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    biz = BusinessEntity(
        user_id=user.id,
        name=payload.name,
        business_type=payload.business_type,
        departments=payload.departments,
        metadata_json=payload.metadata_json,
    )
    db.add(biz)
    await db.flush()

    # Find similar-type businesses for department sharing suggestions
    sim_res = await db.execute(
        select(BusinessEntity).where(
            BusinessEntity.user_id == user.id,
            BusinessEntity.business_type == payload.business_type,
            BusinessEntity.id != biz.id,
        )
    )
    similar = [
        {"id": str(b.id), "name": b.name, "departments": b.departments}
        for b in sim_res.scalars().all()
    ]

    return APIResponse(
        data={
            "id": str(biz.id),
            "name": biz.name,
            "business_type": biz.business_type,
            "departments": biz.departments,
            "similar_businesses": similar,
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/businesses", response_model=APIResponse[list[dict]])
async def list_businesses(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    res = await db.execute(select(BusinessEntity).where(BusinessEntity.user_id == user.id))
    return APIResponse(
        data=[
            {
                "id": str(b.id),
                "name": b.name,
                "business_type": b.business_type,
                "departments": b.departments,
            }
            for b in res.scalars().all()
        ],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
