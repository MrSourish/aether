from base64 import b64encode
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user, require_role
from app.core.exceptions import AetherError
from app.core.security import verify_password
from app.database.session import get_db
from app.models.command import SpeakerProfile
from app.models.entities import User
from app.schemas.common import APIResponse, ResponseMeta
from app.voice.local import (
    MAX_AUDIO_BYTES,
    build_voice_profile,
    check_voice,
    enroll_samples,
    is_short_wake_candidate,
    prepare_voice,
    secondary_speaker_available,
    transcribe_if_verified,
    voice_available,
    whisper_assets_available,
)
from app.voice.registry import voice_registry
from app.voice.tts import render_speech

router = APIRouter(prefix="/voice", tags=["avie-voice"])
CurrentUser = Annotated[User, Depends(get_current_user)]
Database = Annotated[AsyncSession, Depends(get_db)]


class VoiceUpgradeRequest(BaseModel):
    model_id: str
    sha256: str


class VoiceSynthesizeRequest(BaseModel):
    text: str = Field(min_length=1)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    pitch: float = Field(default=1.0, ge=0.5, le=1.5)


class LocalSpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=750)
    language: Literal["en-US", "hi-IN"] = "en-US"
    gender: Literal["male", "female"] = "male"


@router.post("/render", response_model=APIResponse[dict])
async def local_speech(payload: LocalSpeechRequest, _: CurrentUser) -> APIResponse[dict]:
    waveform = await run_in_threadpool(render_speech, payload.text, payload.language, payload.gender)
    return APIResponse(data={"format": "audio/wav", "base64": b64encode(waveform).decode("ascii")})


class WakePhraseUpdate(BaseModel):
    phrase: str = Field(min_length=2, max_length=64)


@router.get("/models", response_model=APIResponse[list[dict]])
async def list_voice_models(
    request: Request,
    _: User = Depends(get_current_user),
) -> APIResponse[list[dict]]:
    return APIResponse(
        data=voice_registry.list_models(),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/models/upgrade", response_model=APIResponse[dict])
async def upgrade_voice_model(
    payload: VoiceUpgradeRequest,
    request: Request,
    _: User = Depends(require_role("owner", "admin")),
) -> APIResponse[dict]:
    data = voice_registry.install_and_activate_tts(payload.model_id, provided_sha256=payload.sha256)
    return APIResponse(
        data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None))
    )


@router.post("/models/rollback", response_model=APIResponse[dict])
async def rollback_voice_model(
    request: Request,
    _: User = Depends(require_role("owner", "admin")),
) -> APIResponse[dict]:
    data = voice_registry.rollback_tts()
    return APIResponse(
        data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None))
    )


@router.post("/enroll-speaker", deprecated=True)
@router.post("/verify-speaker", deprecated=True)
async def unavailable_speaker_verification(_: User = Depends(get_current_user)):
    raise AetherError(
        "SPEAKER_VERIFICATION_UNAVAILABLE", "Use a device passkey to verify your identity.", 501
    )


async def read_voice_upload(file: UploadFile) -> bytes:
    audio = await file.read(MAX_AUDIO_BYTES + 1)
    if len(audio) > MAX_AUDIO_BYTES:
        raise AetherError("VOICE_AUDIO_TOO_LONG", "Record up to 20 seconds.", 413)
    return audio


@router.get("/wake", response_model=APIResponse[dict])
async def wake_status(user: CurrentUser, db: Database) -> APIResponse[dict]:
    profile = await db.get(SpeakerProfile, user.id)
    return APIResponse(
        data={
            "available": voice_available(),
            "enrolled": profile is not None,
            "phrase": profile.wake_phrase if profile else "Hey Aether",
            "profile_version": (
                profile.embeddings.get("version", 1)
                if profile and isinstance(profile.embeddings, dict)
                else 1
                if profile
                else 0
            ),
            "dual_speaker_available": secondary_speaker_available(),
            "speech_model": "Whisper Base" if whisper_assets_available() else "Moonshine",
        }
    )


@router.post("/wake/prepare", response_model=APIResponse[dict])
async def wake_prepare(user: CurrentUser, db: Database) -> APIResponse[dict]:
    profile = await db.get(SpeakerProfile, user.id)
    if profile is None:
        raise AetherError("VOICE_ENROLLMENT_REQUIRED", "Enroll your voice in Control first.", 403)
    await run_in_threadpool(prepare_voice, profile.embeddings)
    return APIResponse(data={"ready": True})


@router.patch("/wake", response_model=APIResponse[dict])
async def update_wake_phrase(
    payload: WakePhraseUpdate, user: CurrentUser, db: Database
) -> APIResponse[dict]:
    profile = await db.get(SpeakerProfile, user.id)
    if profile is None:
        raise AetherError("VOICE_ENROLLMENT_REQUIRED", "Enroll your voice first.", 403)
    phrase = " ".join(payload.phrase.split())
    if len(phrase) < 2 or not all(
        character.isalnum() or character in " '-" for character in phrase
    ):
        raise AetherError(
            "VOICE_PHRASE_INVALID", "Use a short phrase with letters or numbers.", 422
        )
    profile.wake_phrase = phrase
    await db.flush()
    return APIResponse(data={"phrase": phrase})


@router.post("/wake/enroll", response_model=APIResponse[dict])
async def wake_enroll(
    user: CurrentUser,
    db: Database,
    password: Annotated[str, Form(max_length=72)],
    first: Annotated[UploadFile, File()],
    second: Annotated[UploadFile, File()],
    third: Annotated[UploadFile | None, File()] = None,
    check: Annotated[UploadFile | None, File()] = None,
) -> APIResponse[dict]:
    if not await run_in_threadpool(verify_password, password, user.hashed_password):
        raise AetherError(
            "INVALID_CREDENTIALS", "Enter your account password to enroll your voice.", 401
        )
    if (third is None) != (check is None):
        raise AetherError(
            "VOICE_PROFILE_INCOMPLETE",
            "Provide three enrollment samples and a separate voice check.",
            422,
        )
    captures = [await read_voice_upload(first), await read_voice_upload(second)]
    if third and check:
        captures.extend([await read_voice_upload(third), await read_voice_upload(check)])
        vectors = await run_in_threadpool(build_voice_profile, *captures)
    else:
        vectors = await run_in_threadpool(enroll_samples, *captures)
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    profile = await db.get(SpeakerProfile, user.id)
    if profile:
        profile.embeddings = vectors
    else:
        db.add(SpeakerProfile(user_id=user.id, embeddings=vectors))
    await db.flush()
    return APIResponse(
        data={"enrolled": True, "profile_version": 2 if isinstance(vectors, dict) else 1}
    )


@router.post("/wake/check", response_model=APIResponse[dict])
async def wake_check(
    user: CurrentUser,
    db: Database,
    audio: Annotated[UploadFile, File()],
) -> APIResponse[dict]:
    profile = await db.get(SpeakerProfile, user.id)
    if profile is None:
        raise AetherError("VOICE_ENROLLMENT_REQUIRED", "Enroll your voice in Control first.", 403)
    report = await run_in_threadpool(
        check_voice, await read_voice_upload(audio), profile.embeddings
    )
    return APIResponse(data=report)


@router.delete("/wake/enroll", response_model=APIResponse[dict])
async def wake_forget(user: CurrentUser, db: Database) -> APIResponse[dict]:
    await db.execute(delete(SpeakerProfile).where(SpeakerProfile.user_id == user.id))
    return APIResponse(data={"enrolled": False})


@router.post("/wake/utterance", response_model=APIResponse[dict])
async def wake_utterance(
    user: CurrentUser,
    db: Database,
    audio: Annotated[UploadFile, File()],
) -> APIResponse[dict]:
    profile = await db.get(SpeakerProfile, user.id)
    if profile is None:
        raise AetherError("VOICE_ENROLLMENT_REQUIRED", "Enroll your voice in Control first.", 403)
    recording = await read_voice_upload(audio)
    try:
        transcript = await run_in_threadpool(
            transcribe_if_verified,
            recording,
            profile.embeddings,
            profile.wake_phrase,
        )
    except AetherError as error:
        if error.code != "VOICE_AUDIO_INVALID":
            raise
        return APIResponse(data={"text": None, "stage": "audio_too_short"})
    stage = "matched" if transcript else "no_words" if transcript == "" else "speaker_mismatch"
    if transcript is None and await run_in_threadpool(
        is_short_wake_candidate, recording, profile.wake_phrase
    ):
        stage = "wake_candidate"
    return APIResponse(data={"text": transcript, "stage": stage})


@router.post("/synthesize", response_model=APIResponse[dict])
async def synthesize_speech(
    payload: VoiceSynthesizeRequest,
    request: Request,
    _: User = Depends(get_current_user),
) -> APIResponse[dict]:
    adapter = voice_registry.get_active_tts_adapter()
    res = adapter.synthesize(
        payload.text,
        voice_id=voice_registry.profile["voice_id"],
        speed=payload.speed,
        pitch=payload.pitch,
    )
    return APIResponse(
        data={
            "engine": res.engine,
            "voice_id": res.voice_id,
            "chunks": res.chunks,
            "sample_rate_hz": res.sample_rate_hz,
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
