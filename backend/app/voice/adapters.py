from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SynthesisResult:
    engine: str
    voice_id: str
    chunks: list[str]
    speed: float
    pitch: float
    sample_rate_hz: int = 22050


class TTSAdapter(ABC):
    """Provider-independent Text-to-Speech adapter."""

    @property
    @abstractmethod
    def engine_name(self) -> str: ...

    @abstractmethod
    def synthesize(self, text: str, *, voice_id: str, speed: float = 1.0, pitch: float = 1.0) -> SynthesisResult: ...


class STTAdapter(ABC):
    """Provider-independent Speech-to-Text adapter."""

    @property
    @abstractmethod
    def engine_name(self) -> str: ...

    @abstractmethod
    def transcribe(self, audio_bytes: bytes, *, model_size: str = "tiny") -> dict: ...


def chunk_speech_text(text: str, max_chars: int = 180) -> list[str]:
    """Split text at sentence boundaries without unnatural mid-sentence cuts."""
    sentences = [s.strip() for s in text.replace("\n", " ").split(".") if s.strip()]
    chunks: list[str] = []
    current = ""
    for s in sentences:
        candidate = f"{current}. {s}".strip(". ") if current else s
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current + ".")
            current = s
    if current:
        chunks.append(current + ".")
    return chunks


class PiperTTSAdapter(TTSAdapter):
    @property
    def engine_name(self) -> str:
        return "piper"

    def synthesize(self, text: str, *, voice_id: str = "en_US-lessac-medium", speed: float = 1.0, pitch: float = 1.0) -> SynthesisResult:
        return SynthesisResult(
            engine="piper",
            voice_id=voice_id,
            chunks=chunk_speech_text(text),
            speed=speed,
            pitch=pitch,
        )


class KokoroTTSAdapter(TTSAdapter):
    """Future CPU-compatible ONNX adapter for Kokoro 82M."""

    @property
    def engine_name(self) -> str:
        return "kokoro"

    def synthesize(self, text: str, *, voice_id: str = "af_sky", speed: float = 1.0, pitch: float = 1.0) -> SynthesisResult:
        return SynthesisResult(
            engine="kokoro",
            voice_id=voice_id,
            chunks=chunk_speech_text(text),
            speed=speed,
            pitch=pitch,
            sample_rate_hz=24000,
        )


class WhisperCppSTTAdapter(STTAdapter):
    @property
    def engine_name(self) -> str:
        return "whisper.cpp"

    def transcribe(self, audio_bytes: bytes, *, model_size: str = "tiny") -> dict:
        return {
            "engine": "whisper.cpp",
            "model_size": model_size,
            "bytes_received": len(audio_bytes),
            "text": "",
            "vad": "silero_vad_ready",
        }
