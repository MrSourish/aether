import asyncio
import csv
import io
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.models.entities import User
from app.models.operations import MarketWatch, WorkItem
from app.models.platform import AIPersona
from app.repositories.audit_repo import AuditRepository
from app.schemas.common import APIResponse

router = APIRouter(prefix="/operations", tags=["operations"])
CurrentUser = Annotated[User, Depends(get_current_user)]
Database = Annotated[AsyncSession, Depends(get_db)]
Domain = Literal["personal", "professional"]
Kind = Literal["task", "routine", "lead"]


class WorkCreate(BaseModel):
    domain: Domain
    kind: Kind
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    notes: str = Field(default="", max_length=4000)
    contact: str = Field(default="", max_length=200)
    due_at: AwareDatetime | None = None
    recurrence_days: Literal[1, 7] | None = None

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.kind == "routine" and (self.due_at is None or self.recurrence_days is None):
            raise ValueError("A routine needs its first due time and a repeat interval.")
        if self.kind != "routine" and self.recurrence_days is not None:
            raise ValueError("Repeat intervals apply to routines.")
        if self.kind == "lead" and self.domain != "professional":
            raise ValueError("Lead tracking belongs to the Business workspace.")
        return self


class WorkAction(BaseModel):
    action: Literal["complete", "waiting", "reopen"]
    expected_completions: int = Field(ge=0)
    expected_status: Literal["open", "waiting", "done"]


class WatchCreate(BaseModel):
    symbol: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=24)
    ]


class PricesImport(BaseModel):
    csv: str = Field(min_length=1, max_length=64000)


class LightAction(BaseModel):
    state: Literal["on", "off"]


class AssistantPreferences(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)] = (
        "Aether"
    )
    voice_language: Literal["en-US", "hi-IN"] = "en-US"
    voice_gender: Literal["male", "female"] = "male"
    default_workspace: Domain = "personal"


@router.get("/preferences", response_model=APIResponse[AssistantPreferences])
async def get_preferences(user: CurrentUser, db: Database) -> APIResponse[AssistantPreferences]:
    persona = await db.scalar(select(AIPersona).where(AIPersona.user_id == user.id))
    default = AssistantPreferences()
    if persona is None:
        return APIResponse(data=default)
    saved = persona.preferences.get("command_center", {})
    if not isinstance(saved, dict):
        saved = {}
    preferences = AssistantPreferences.model_validate(
        {
            key: saved.get(key, getattr(default, key))
            for key in ("voice_language", "voice_gender", "default_workspace")
        }
    )
    preferences.name = persona.ai_name
    return APIResponse(data=preferences)


@router.put("/preferences", response_model=APIResponse[AssistantPreferences])
async def save_preferences(
    payload: AssistantPreferences, user: CurrentUser, db: Database
) -> APIResponse[AssistantPreferences]:
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    persona = await db.scalar(select(AIPersona).where(AIPersona.user_id == user.id))
    saved = payload.model_dump(exclude={"name"})
    if persona is None:
        db.add(
            AIPersona(user_id=user.id, ai_name=payload.name, preferences={"command_center": saved})
        )
    else:
        persona.ai_name = payload.name
        persona.preferences = {**persona.preferences, "command_center": saved}
    await db.flush()
    return APIResponse(data=payload)


def gadget_config(user: User) -> tuple[str, tuple[str, ...]] | None:
    if user.id != settings.AETHER_HOME_OPERATOR_ID or not settings.AETHER_HOME_TOKEN:
        return None
    base = settings.AETHER_HOME_URL.rstrip("/")
    origin = urlsplit(base)
    if (
        origin.scheme not in {"http", "https"}
        or not origin.hostname
        or origin.username
        or origin.path
        or origin.query
        or origin.fragment
    ):
        return None
    names = tuple(
        dict.fromkeys(
            item.strip()
            for item in settings.AETHER_HOME_LIGHTS.split(",")
            if re.fullmatch(r"light\.[a-z0-9_]+", item.strip())
        )
    )[:20]
    return (base, names) if names else None


async def gadget_state(client: httpx.AsyncClient, entity: str) -> dict:
    response = await client.get(f"/api/states/{entity}")
    if response.status_code == 404:
        return {"id": entity, "name": entity, "state": "unavailable"}
    response.raise_for_status()
    data = response.json()
    return {
        "id": entity,
        "name": data.get("attributes", {}).get("friendly_name", entity),
        "state": data.get("state", "unknown"),
    }


def gadget_client(base: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        base_url=base,
        headers={"Authorization": f"Bearer {settings.AETHER_HOME_TOKEN}"},
        timeout=5,
        follow_redirects=False,
        trust_env=False,
    )


@router.get("/gadgets", response_model=APIResponse[dict])
async def gadgets(user: CurrentUser) -> APIResponse[dict]:
    config = gadget_config(user)
    if config is None:
        return APIResponse(data={"configured": False, "lights": []})
    base, names = config
    try:
        async with gadget_client(base) as client:
            lights = await asyncio.gather(*(gadget_state(client, entity) for entity in names))
    except (httpx.HTTPError, ValueError, AttributeError) as error:
        raise AetherError(
            "GADGET_UNAVAILABLE", "Home Assistant returned no usable device state.", 502
        ) from error
    return APIResponse(data={"configured": True, "lights": lights})


@router.post("/gadgets/{entity}", response_model=APIResponse[dict])
async def set_light(
    entity: str, payload: LightAction, user: CurrentUser, db: Database
) -> APIResponse[dict]:
    config = gadget_config(user)
    if config is None or entity not in config[1]:
        raise AetherError("GADGET_FORBIDDEN", "This light is unavailable to this account.", 403)
    try:
        async with gadget_client(config[0]) as client:
            response = await client.post(
                f"/api/services/light/turn_{payload.state}", json={"entity_id": entity}
            )
            response.raise_for_status()
            current = await gadget_state(client, entity)
    except (httpx.HTTPError, ValueError, AttributeError) as error:
        raise AetherError(
            "GADGET_UNCONFIRMED", "Home Assistant could not confirm the light state.", 502
        ) from error
    await AuditRepository(db).record(
        actor_id=user.id,
        action="operations.light_control",
        resource_type="home_assistant_light",
        resource_id=entity,
        details={"requested": payload.state, "observed": current["state"]},
    )
    return APIResponse(data=current)


def utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def show_item(row: WorkItem) -> dict:
    return {
        "id": str(row.id),
        "title": row.title,
        "domain": row.domain,
        "kind": row.kind,
        "notes": row.notes,
        "contact": row.contact,
        "status": row.status,
        "due_at": utc(row.due_at) if row.due_at else None,
        "recurrence_days": row.recurrence_days,
        "completions": row.completions,
    }


@router.get("/items", response_model=APIResponse[list[dict]])
async def list_work(user: CurrentUser, db: Database, domain: Domain) -> APIResponse[list[dict]]:
    rows = await db.scalars(
        select(WorkItem)
        .where(WorkItem.user_id == user.id, WorkItem.domain == domain)
        .order_by(
            (WorkItem.status == "done").asc(),
            WorkItem.due_at.asc().nulls_last(),
            WorkItem.created_at.desc(),
        )
        .limit(200)
    )
    return APIResponse(data=[show_item(row) for row in rows])


@router.get("/briefing", response_model=APIResponse[dict])
async def briefing(user: CurrentUser, db: Database, domain: Domain) -> APIResponse[dict]:
    open_items = (
        WorkItem.user_id == user.id,
        WorkItem.domain == domain,
        WorkItem.status != "done",
    )
    total = await db.scalar(select(func.count()).select_from(WorkItem).where(*open_items))
    due = WorkItem.due_at <= datetime.now(UTC)
    due_count = await db.scalar(select(func.count()).select_from(WorkItem).where(*open_items, due))
    next_due = await db.scalars(
        select(WorkItem.title).where(*open_items, due).order_by(WorkItem.due_at).limit(3)
    )
    return APIResponse(data={"open": total, "due": due_count, "due_titles": next_due.all()})


@router.post("/items", response_model=APIResponse[dict], status_code=201)
async def create_work(payload: WorkCreate, user: CurrentUser, db: Database) -> APIResponse[dict]:
    row = WorkItem(user_id=user.id, **payload.model_dump())
    db.add(row)
    await db.flush()
    return APIResponse(data=show_item(row))


@router.patch("/items/{item_id}", response_model=APIResponse[dict])
async def advance_work(
    item_id: UUID, payload: WorkAction, user: CurrentUser, db: Database
) -> APIResponse[dict]:
    row = await db.scalar(
        select(WorkItem)
        .where(WorkItem.id == item_id, WorkItem.user_id == user.id)
        .with_for_update()
    )
    if row is None:
        raise AetherError("WORK_NOT_FOUND", "Work item is unavailable.", 404)
    if (row.completions, row.status) != (payload.expected_completions, payload.expected_status):
        raise AetherError(
            "WORK_CHANGED", "This item changed. Refresh the work board and try again.", 409
        )
    if payload.action == "complete" and row.status != "done":
        now = datetime.now(UTC)
        row.completions += 1
        row.completed_at = now
        if row.recurrence_days and row.due_at:
            previous = utc(row.due_at)
            interval = timedelta(days=row.recurrence_days)
            row.due_at = previous + interval * max(1, (now - previous) // interval + 1)
            row.status = "open"
        else:
            row.status = "done"
    elif payload.action == "waiting" and row.kind == "lead" and row.status == "open":
        row.status = "waiting"
    elif payload.action == "reopen" and row.status != "open":
        row.status = "open"
    else:
        raise AetherError("WORK_ACTION_INVALID", "That action is unavailable for this item.", 409)
    await db.flush()
    return APIResponse(data=show_item(row))


@router.delete("/items/{item_id}", response_model=APIResponse[dict])
async def delete_work(item_id: UUID, user: CurrentUser, db: Database) -> APIResponse[dict]:
    removed = await db.scalar(
        delete(WorkItem)
        .where(
            WorkItem.id == item_id,
            WorkItem.user_id == user.id,
        )
        .returning(WorkItem.id)
    )
    if removed is None:
        raise AetherError("WORK_NOT_FOUND", "Work item is unavailable.", 404)
    return APIResponse(data={"removed": True})


def parse_prices(rows) -> list[dict]:
    result: dict[str, Decimal] = {}
    for index, (day, value) in enumerate(rows):
        if index >= 1500:
            raise ValueError("too many prices")
        when = date.fromisoformat(day.strip()).isoformat()
        close = Decimal(value.strip())
        if (
            not close.is_finite()
            or not Decimal("0.000001") <= close <= Decimal(1_000_000_000)
            or when in result
        ):
            raise ValueError("invalid close or duplicate date")
        result[when] = close
    if not result:
        raise ValueError("missing prices")
    return [{"date": day, "close": str(result[day])} for day in sorted(result)]


def show_watch(row: MarketWatch, include_prices: bool = False) -> dict:
    prices = row.closes
    return {
        "id": str(row.id),
        "symbol": row.symbol,
        "source": row.source,
        "count": len(prices),
        "latest": prices[-1] if prices else None,
        **({"prices": prices} if include_prices else {}),
    }


async def owned_watch(watch_id: UUID, user: User, db: AsyncSession) -> MarketWatch:
    row = await db.scalar(
        select(MarketWatch).where(MarketWatch.id == watch_id, MarketWatch.user_id == user.id)
    )
    if row is None:
        raise AetherError("WATCH_NOT_FOUND", "Watchlist symbol is unavailable.", 404)
    return row


@router.get("/markets", response_model=APIResponse[dict])
async def markets(user: CurrentUser, db: Database) -> APIResponse[dict]:
    rows = await db.scalars(
        select(MarketWatch)
        .where(MarketWatch.user_id == user.id)
        .order_by(MarketWatch.symbol)
        .limit(100)
    )
    return APIResponse(
        data={
            "items": [show_watch(row) for row in rows],
            "remote_enabled": bool(settings.ALPHA_VANTAGE_API_KEY),
        }
    )


@router.post("/markets", response_model=APIResponse[dict], status_code=201)
async def add_watch(payload: WatchCreate, user: CurrentUser, db: Database) -> APIResponse[dict]:
    if not all(char.isascii() and (char.isalnum() or char in ".-") for char in payload.symbol):
        raise AetherError(
            "MARKET_SYMBOL_INVALID",
            "Enter a ticker using letters, numbers, periods, or hyphens.",
            422,
        )
    row = MarketWatch(symbol=payload.symbol.upper(), user_id=user.id)
    db.add(row)
    try:
        await db.flush()
    except IntegrityError as error:
        raise AetherError(
            "WATCH_EXISTS", "That symbol is already in your watchlist.", 409
        ) from error
    return APIResponse(data=show_watch(row, True))


@router.get("/markets/{watch_id}", response_model=APIResponse[dict])
async def market_history(
    watch_id: UUID,
    user: CurrentUser,
    db: Database,
    days: int = Query(default=60, ge=5, le=365),
) -> APIResponse[dict]:
    row = await owned_watch(watch_id, user, db)
    result = show_watch(row)
    result["prices"] = row.closes[-days:]
    return APIResponse(data=result)


@router.put("/markets/{watch_id}/prices", response_model=APIResponse[dict])
async def import_prices(
    watch_id: UUID, payload: PricesImport, user: CurrentUser, db: Database
) -> APIResponse[dict]:
    row = await owned_watch(watch_id, user, db)
    try:
        reader = csv.DictReader(io.StringIO(payload.csv.lstrip("\ufeff")), strict=True)
        row.closes = parse_prices((line["date"], line["close"]) for line in reader)
    except (csv.Error, ValueError, InvalidOperation, KeyError, AttributeError) as error:
        raise AetherError(
            "MARKET_CSV_INVALID",
            "Use a date,close CSV with unique ISO dates and positive closing prices.",
            422,
        ) from error
    row.source = "CSV import"
    await db.flush()
    return APIResponse(data=show_watch(row))


@router.post("/markets/{watch_id}/refresh", response_model=APIResponse[dict])
async def refresh_prices(watch_id: UUID, user: CurrentUser, db: Database) -> APIResponse[dict]:
    row = await owned_watch(watch_id, user, db)
    if not settings.ALPHA_VANTAGE_API_KEY:
        raise AetherError(
            "MARKET_FEED_UNCONFIGURED",
            "Configure the market feed or import a closing-price CSV.",
            503,
        )
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                "https://www.alphavantage.co/query",
                params={
                    "function": "TIME_SERIES_DAILY",
                    "symbol": row.symbol,
                    "outputsize": "compact",
                    "apikey": settings.ALPHA_VANTAGE_API_KEY,
                },
            )
        response.raise_for_status()
        series = response.json()["Time Series (Daily)"]
        prices = parse_prices((day, fields["4. close"]) for day, fields in series.items())
    except (httpx.HTTPError, KeyError, ValueError, InvalidOperation, AttributeError) as error:
        raise AetherError(
            "MARKET_FEED_UNAVAILABLE",
            "The feed returned no usable daily prices. Check the ticker or feed quota.",
            502,
        ) from error
    row.closes, row.source = prices, "Alpha Vantage"
    await db.flush()
    return APIResponse(data=show_watch(row))


@router.delete("/markets/{watch_id}", response_model=APIResponse[dict])
async def remove_watch(watch_id: UUID, user: CurrentUser, db: Database) -> APIResponse[dict]:
    await db.delete(await owned_watch(watch_id, user, db))
    return APIResponse(data={"removed": True})
