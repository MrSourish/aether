import json
from datetime import UTC, datetime, timedelta
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import parse_authentication_credential_json
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorAttachment,
    AuthenticatorSelectionCriteria,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.api.deps import get_current_user_with_jti
from app.core.config import settings
from app.core.exceptions import AetherError
from app.core.security import create_access_token, verify_password
from app.database.session import get_db
from app.models.command import Passkey, PasskeyChallenge
from app.models.entities import User
from app.repositories.user_repo import UserRepository
from app.schemas.auth import TokenResponse
from app.schemas.common import APIResponse

router = APIRouter(prefix="/auth/passkeys", tags=["passkeys"])
AuthenticatedSession = Annotated[tuple[User, str], Depends(get_current_user_with_jti)]
Database = Annotated[AsyncSession, Depends(get_db)]


class PasswordCheck(BaseModel):
    password: str = Field(min_length=1, max_length=72)


class PasskeyResponse(BaseModel):
    ceremony_id: UUID
    credential: dict


def relying_party() -> tuple[str, str]:
    origin = settings.AETHER_PASSKEY_ORIGIN.rstrip("/")
    host = urlsplit(origin).hostname
    if not host or (not origin.startswith("https://") and host != "localhost"):
        raise AetherError("PASSKEY_ORIGIN", "Configure an HTTPS frontend origin for passkeys.", 503)
    return host, origin


async def challenge_options(
    db: AsyncSession, options, user_id: UUID | None = None, jti: str | None = None
) -> APIResponse[dict]:
    now = datetime.now(UTC)
    await db.execute(delete(PasskeyChallenge).where(PasskeyChallenge.expires_at <= now))
    row = PasskeyChallenge(
        user_id=user_id,
        session_jti=jti,
        challenge=options.challenge,
        expires_at=now + timedelta(seconds=120),
    )
    db.add(row)
    await db.flush()
    return APIResponse(
        data={"ceremony_id": str(row.id), "options": json.loads(options_to_json(options))}
    )


async def consume_challenge(
    db: AsyncSession, ceremony_id: UUID, user_id: UUID | None = None, jti: str | None = None
) -> bytes:
    challenge = await db.scalar(
        delete(PasskeyChallenge)
        .where(
            PasskeyChallenge.id == ceremony_id,
            PasskeyChallenge.user_id == user_id,
            PasskeyChallenge.session_jti == jti,
            PasskeyChallenge.expires_at > datetime.now(UTC),
        )
        .returning(PasskeyChallenge.challenge)
    )
    if challenge is None:
        raise AetherError("PASSKEY_CHALLENGE", "The passkey prompt expired. Start again.", 400)
    # Consume the challenge even when signature verification fails.
    await db.commit()
    return challenge


@router.get("", response_model=APIResponse[list[dict]])
async def list_passkeys(
    auth: AuthenticatedSession,
    db: Database,
) -> APIResponse[list[dict]]:
    rows = await db.scalars(
        select(Passkey).where(Passkey.user_id == auth[0].id).order_by(Passkey.created_at)
    )
    return APIResponse(data=[{"id": str(row.id), "created_at": row.created_at} for row in rows])


@router.delete("/{passkey_id}", response_model=APIResponse[dict])
async def remove_passkey(
    passkey_id: UUID,
    auth: AuthenticatedSession,
    db: Database,
) -> APIResponse[dict]:
    removed = await db.scalar(
        delete(Passkey)
        .where(
            Passkey.id == passkey_id,
            Passkey.user_id == auth[0].id,
        )
        .returning(Passkey.id)
    )
    if removed is None:
        raise AetherError("PASSKEY_NOT_FOUND", "Passkey unavailable.", 404)
    return APIResponse(data={"removed": True})


@router.post("/register/options", response_model=APIResponse[dict])
async def registration_options(
    payload: PasswordCheck,
    auth: AuthenticatedSession,
    db: Database,
) -> APIResponse[dict]:
    user, jti = auth
    rp_id, _ = relying_party()
    if not await run_in_threadpool(
        verify_password,
        payload.password,
        user.hashed_password,
    ):
        raise AetherError("INVALID_CREDENTIALS", "Enter your current password.", 401)
    options = generate_registration_options(
        rp_id=rp_id,
        rp_name="Aether",
        user_id=user.id.bytes,
        user_name=user.username,
        timeout=90_000,
        authenticator_selection=AuthenticatorSelectionCriteria(
            authenticator_attachment=AuthenticatorAttachment.PLATFORM,
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
    )
    return await challenge_options(db, options, user.id, jti)


@router.post("/register/verify", response_model=APIResponse[dict], status_code=201)
async def register_passkey(
    payload: PasskeyResponse,
    auth: AuthenticatedSession,
    db: Database,
) -> APIResponse[dict]:
    user, jti = auth
    rp_id, origin = relying_party()
    challenge = await consume_challenge(db, payload.ceremony_id, user.id, jti)
    try:
        result = verify_registration_response(
            credential=payload.credential,
            expected_challenge=challenge,
            expected_rp_id=rp_id,
            expected_origin=origin,
            require_user_verification=True,
        )
    except (WebAuthnException, ValueError, TypeError) as exc:
        raise AetherError(
            "PASSKEY_VERIFY", "The device could not verify passkey enrollment.", 400
        ) from exc
    if await db.scalar(select(Passkey.id).where(Passkey.credential_id == result.credential_id)):
        raise AetherError("PASSKEY_EXISTS", "This passkey is already enrolled.", 409)
    row = Passkey(
        user_id=user.id,
        credential_id=result.credential_id,
        public_key=result.credential_public_key,
        sign_count=result.sign_count,
    )
    db.add(row)
    await db.flush()
    return APIResponse(data={"id": str(row.id), "created_at": row.created_at})


@router.post("/login/options", response_model=APIResponse[dict])
async def authentication_options(db: Database) -> APIResponse[dict]:
    rp_id, _ = relying_party()
    options = generate_authentication_options(
        rp_id=rp_id,
        timeout=90_000,
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    return await challenge_options(db, options)


@router.post("/login/verify", response_model=APIResponse[TokenResponse])
async def authenticate_passkey(
    payload: PasskeyResponse,
    db: Database,
) -> APIResponse[TokenResponse]:
    rp_id, origin = relying_party()
    challenge = await consume_challenge(db, payload.ceremony_id)
    invalid = AetherError("PASSKEY_VERIFY", "The device could not verify this passkey.", 401)
    try:
        assertion = parse_authentication_credential_json(payload.credential)
        row = await db.scalar(
            select(Passkey).where(Passkey.credential_id == assertion.raw_id).with_for_update()
        )
        if row is None or assertion.response.user_handle != row.user_id.bytes:
            raise invalid
        user = await db.get(User, row.user_id)
        if user is None or not user.is_active:
            raise invalid
        result = verify_authentication_response(
            credential=assertion,
            expected_challenge=challenge,
            expected_rp_id=rp_id,
            expected_origin=origin,
            credential_public_key=row.public_key,
            credential_current_sign_count=row.sign_count,
            require_user_verification=True,
        )
    except (WebAuthnException, ValueError, TypeError) as exc:
        raise invalid from exc
    row.sign_count = result.new_sign_count
    token, jti, expiry = create_access_token(str(user.id), user.role)
    await UserRepository(db).create_session(user_id=user.id, token_jti=jti, expires_at=expiry)
    return APIResponse(data=TokenResponse(access_token=token, expires_at=expiry))
