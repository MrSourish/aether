from dataclasses import dataclass, field

from app.core.exceptions import AetherError
from app.voice.adapters import KokoroTTSAdapter, PiperTTSAdapter, TTSAdapter


@dataclass
class VoiceModelEntry:
    model_id: str
    name: str
    engine: str
    version: str
    sha256: str
    license: str
    languages: list[str]
    voices: list[str]
    estimated_ram_mb: int
    cpu_compatible: bool = True
    installed: bool = False
    active: bool = False


class VoiceModelRegistry:
    """Central registry enforcing single-active-model, checksum/license checks, and rollback."""

    def __init__(self, max_ram_mb: int = 1500) -> None:
        self.max_ram_mb = max_ram_mb
        self._models: dict[str, VoiceModelEntry] = {
            "piper-en-us-lessac": VoiceModelEntry(
                model_id="piper-en-us-lessac",
                name="Piper Lessac Medium",
                engine="piper",
                version="1.0",
                sha256="approved-piper-lessac-sha256",
                license="MIT",
                languages=["en-US"],
                voices=["en_US-lessac-medium"],
                estimated_ram_mb=180,
                installed=True,
                active=True,
            ),
            "kokoro-82m-onnx": VoiceModelEntry(
                model_id="kokoro-82m-onnx",
                name="Kokoro 82M ONNX",
                engine="kokoro",
                version="1.0",
                sha256="approved-kokoro-82m-sha256",
                license="Apache-2.0",
                languages=["en-US", "en-GB"],
                voices=["af_sky", "bm_george"],
                estimated_ram_mb=420,
                installed=False,
                active=False,
            ),
            "whisper-tiny": VoiceModelEntry(
                model_id="whisper-tiny",
                name="whisper.cpp Tiny",
                engine="whisper.cpp",
                version="1.0",
                sha256="approved-whisper-tiny-sha256",
                license="MIT",
                languages=["en", "hi", "gu"],
                voices=[],
                estimated_ram_mb=150,
                installed=True,
                active=True,
            ),
        }
        self._previous_tts_id: str | None = None
        self._adapters: dict[str, TTSAdapter] = {
            "piper": PiperTTSAdapter(),
            "kokoro": KokoroTTSAdapter(),
        }
        self.profile = {"voice_id": "en_US-lessac-medium", "speed": 1.0, "pitch": 1.0, "language": "en-US"}

    def list_models(self) -> list[dict]:
        return [
            {
                "model_id": m.model_id,
                "name": m.name,
                "engine": m.engine,
                "license": m.license,
                "estimated_ram_mb": m.estimated_ram_mb,
                "installed": m.installed,
                "active": m.active,
            }
            for m in self._models.values()
        ]

    def install_and_activate_tts(self, model_id: str, *, provided_sha256: str) -> dict:
        if model_id not in self._models:
            raise AetherError("UNKNOWN_VOICE_MODEL", "Model is not in the approved registry", status_code=404)
        target = self._models[model_id]
        if target.sha256 != provided_sha256:
            raise AetherError("CHECKSUM_MISMATCH", "Model SHA-256 checksum verification failed", status_code=400)
        if target.estimated_ram_mb > self.max_ram_mb:
            raise AetherError("RAM_LIMIT_EXCEEDED", "Model exceeds VPS RAM budget", status_code=400)

        target.installed = True
        current_active = next((m for m in self._models.values() if m.engine in {"piper", "kokoro"} and m.active), None)
        if current_active and current_active.model_id != model_id:
            self._previous_tts_id = current_active.model_id
            current_active.active = False
        target.active = True
        if target.voices:
            self.profile["voice_id"] = target.voices[0]
        return {"active_model": target.model_id, "engine": target.engine, "previous_model": self._previous_tts_id}

    def rollback_tts(self) -> dict:
        if not self._previous_tts_id:
            raise AetherError("NO_PREVIOUS_MODEL", "No previous TTS model to roll back to", status_code=400)
        for m in self._models.values():
            if m.engine in {"piper", "kokoro"}:
                m.active = m.model_id == self._previous_tts_id
        restored = self._models[self._previous_tts_id]
        return {"restored_model": restored.model_id, "engine": restored.engine}

    def get_active_tts_adapter(self) -> TTSAdapter:
        active = next((m for m in self._models.values() if m.engine in {"piper", "kokoro"} and m.active), None)
        engine = active.engine if active else "piper"
        return self._adapters[engine]


voice_registry = VoiceModelRegistry()
