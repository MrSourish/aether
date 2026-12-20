import importlib.util
import io
import math
import re
import struct
import wave
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from threading import Lock

from app.core.config import settings
from app.core.exceptions import AetherError
from app.core.logging import logger

SAMPLE_RATE = 16_000
MAX_AUDIO_BYTES = SAMPLE_RATE * 2 * 20 + 44
ASR_DIR = "sherpa-onnx-moonshine-tiny-en-int8"
ASR_FILES = (
    "preprocess.onnx",
    "encode.int8.onnx",
    "uncached_decode.int8.onnx",
    "cached_decode.int8.onnx",
    "tokens.txt",
)
KWS_DIR = "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
KWS_NETWORKS = tuple(
    f"{layer}-epoch-12-avg-2-chunk-16-left-64.int8.onnx"
    for layer in ("encoder", "decoder", "joiner")
)
KWS_FILES = ("tokens.txt", "bpe.model", "keywords.txt", *KWS_NETWORKS)
WHISPER_DIR = "sherpa-onnx-whisper-base"
WHISPER_FILES = ("base-encoder.int8.onnx", "base-decoder.int8.onnx", "base-tokens.txt")
SECONDARY_SPEAKER_FILE = "speaker-resnet34.onnx"
SpeakerTemplate = list[list[float]] | dict
inference_lock = Lock()


def voice_available() -> bool:
    root = Path(settings.AETHER_VOICE_MODEL_PATH)
    return bool(
        importlib.util.find_spec("sherpa_onnx")
        and (root / "speaker.onnx").is_file()
        and all((root / ASR_DIR / filename).is_file() for filename in ASR_FILES)
    )


def keyword_assets_available() -> bool:
    root = Path(settings.AETHER_VOICE_MODEL_PATH) / KWS_DIR
    return all((root / filename).is_file() for filename in KWS_FILES)


def whisper_assets_available() -> bool:
    root = Path(settings.AETHER_VOICE_MODEL_PATH) / WHISPER_DIR
    return all((root / filename).is_file() for filename in WHISPER_FILES)


def secondary_speaker_available() -> bool:
    return (Path(settings.AETHER_VOICE_MODEL_PATH) / SECONDARY_SPEAKER_FILE).is_file()


def read_samples(audio: bytes, min_seconds: float) -> list[float]:
    try:
        with wave.open(io.BytesIO(audio), "rb") as stream:
            if (stream.getnchannels(), stream.getsampwidth(), stream.getframerate()) != (
                1,
                2,
                SAMPLE_RATE,
            ):
                raise ValueError
            if not int(SAMPLE_RATE * min_seconds) <= stream.getnframes() <= SAMPLE_RATE * 20:
                raise ValueError
            frames = stream.readframes(stream.getnframes())
            if len(frames) != 2 * stream.getnframes():
                raise ValueError
    except (wave.Error, EOFError, ValueError) as error:
        raise AetherError(
            "VOICE_AUDIO_INVALID", "Record a clear, longer voice sample.", 422
        ) from error
    return [value / 32768 for (value,) in struct.iter_unpack("<h", frames)]


@lru_cache(maxsize=1)
def engines():
    if not voice_available():
        raise AetherError(
            "VOICE_RUNTIME_UNAVAILABLE", "Install the local voice runtime and models.", 503
        )
    import sherpa_onnx

    root = Path(settings.AETHER_VOICE_MODEL_PATH)
    asr = root / ASR_DIR
    files = [str(asr / file) for file in ASR_FILES]
    try:
        extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
            sherpa_onnx.SpeakerEmbeddingExtractorConfig(
                model=str(root / "speaker.onnx"),
                provider="cpu",
                num_threads=2,
            )
        )
        recognizer = sherpa_onnx.OfflineRecognizer.from_moonshine(*files, num_threads=2)
    except (RuntimeError, ValueError, OSError, ImportError) as error:
        raise AetherError(
            "VOICE_RUNTIME_UNAVAILABLE", "The local voice models could not load.", 503
        ) from error
    return extractor, recognizer


def embedding(extractor, samples: list[float]) -> list[float]:
    stream = extractor.create_stream()
    stream.accept_waveform(SAMPLE_RATE, samples)
    stream.input_finished()
    if not extractor.is_ready(stream):
        raise AetherError("VOICE_AUDIO_INVALID", "Record a clear, longer voice sample.", 422)
    vector = extractor.compute(stream)
    norm = math.sqrt(sum(float(value) ** 2 for value in vector))
    if not math.isfinite(norm) or norm == 0:
        raise AetherError("VOICE_AUDIO_INVALID", "Record a clear voice sample.", 422)
    return [float(value) / norm for value in vector]


def similarity(first: list[float], second: list[float]) -> float:
    if len(first) != len(second):
        return -1
    return sum(a * b for a, b in zip(first, second, strict=True))


def centroid(templates: list[list[float]]) -> list[float]:
    if len(templates) < 2 or any(len(template) != len(templates[0]) for template in templates):
        return []
    combined = [sum(column) for column in zip(*templates, strict=True)]
    norm = math.sqrt(sum(value * value for value in combined))
    return [value / norm for value in combined] if norm and math.isfinite(norm) else []


def match_score(candidate: list[float], templates: list[list[float]]) -> float:
    center = centroid(templates)
    if not center:
        return -1
    # A high match to one recording alone cannot override the rest of the profile.
    corroborated = sorted((similarity(candidate, sample) for sample in templates), reverse=True)[1]
    return min(similarity(candidate, center), corroborated + 0.13)


@lru_cache(maxsize=1)
def secondary_extractor():
    if not secondary_speaker_available():
        raise AetherError(
            "VOICE_PROFILE_ENGINE_UNAVAILABLE",
            "The second local speaker model is unavailable.",
            503,
        )
    import sherpa_onnx

    return sherpa_onnx.SpeakerEmbeddingExtractor(
        sherpa_onnx.SpeakerEmbeddingExtractorConfig(
            model=str(Path(settings.AETHER_VOICE_MODEL_PATH) / SECONDARY_SPEAKER_FILE),
            provider="cpu",
            num_threads=2,
        ),
    )


@lru_cache(maxsize=1)
def whisper_recognizer():
    if not whisper_assets_available():
        return None
    import sherpa_onnx

    root = Path(settings.AETHER_VOICE_MODEL_PATH) / WHISPER_DIR
    files = (str(root / file) for file in WHISPER_FILES)
    try:
        return sherpa_onnx.OfflineRecognizer.from_whisper(
            *files,
            language="",
            task="translate",
            num_threads=2,
        )
    except (RuntimeError, OSError, ValueError):
        logger.warning("Local Whisper model could not load. Using the existing speech model.")
        return None


def usable_recording(audio: bytes) -> list[float]:
    samples = read_samples(audio, 3)
    if sum(abs(sample) >= 0.985 for sample in samples) > len(samples) * 0.02:
        raise AetherError(
            "VOICE_AUDIO_CLIPPED",
            "The microphone is clipping. Lower its input level or move back slightly.",
            422,
        )
    window = 640
    voiced = sum(
        sum(value * value for value in samples[index : index + window]) > 0.006**2 * window
        for index in range(0, len(samples) - window, window)
    )
    if voiced < 45:
        raise AetherError(
            "VOICE_AUDIO_INVALID", "Speak for at least two seconds at your normal volume.", 422
        )
    return samples


def speaker_matches(extractor, samples: list[float], profile: SpeakerTemplate) -> bool:
    threshold = settings.AETHER_SPEAKER_THRESHOLD
    if isinstance(profile, list):
        return match_score(embedding(extractor, samples), profile) >= threshold
    if profile.get("version") != 2:
        return False
    primary = match_score(embedding(extractor, samples), profile["eres2net"])
    if primary < threshold - 0.10:
        return False
    secondary = match_score(embedding(secondary_extractor(), samples), profile["wespeaker"])
    return secondary >= 0.52 and (primary + secondary) / 2 >= (threshold + 0.62) / 2


def build_voice_profile(
    first: bytes,
    second: bytes,
    third: bytes,
    check: bytes,
) -> dict:
    if len({first, second, third, check}) != 4:
        raise AetherError(
            "VOICE_DUPLICATE_SAMPLE", "Record each of the four samples separately.", 422
        )
    captures = [usable_recording(clip) for clip in (first, second, third, check)]
    with inference_lock:
        primary, _ = engines()
        secondary = secondary_extractor()
        profile = {
            "version": 2,
            "eres2net": [embedding(primary, audio) for audio in captures[:3]],
            "wespeaker": [embedding(secondary, audio) for audio in captures[:3]],
        }
        if any(
            min(similarity(a, b) for a, b in combinations(profile[model], 2)) < 0.48
            for model in ("eres2net", "wespeaker")
        ):
            raise AetherError(
                "VOICE_SAMPLES_MISMATCH",
                "The enrollment recordings disagree. Use the same microphone and speak at your normal distance.",
                422,
            )
        if not speaker_matches(primary, captures[3], profile):
            raise AetherError(
                "VOICE_CHECK_MISMATCH",
                "The fourth recording did not match the new profile. Record it again with the same microphone.",
                422,
            )
    return profile


def check_voice(audio: bytes, profile: SpeakerTemplate) -> dict:
    samples = usable_recording(audio)
    with inference_lock:
        extractor, recognizer = engines()
        if not speaker_matches(extractor, samples, profile):
            return {"matched": False, "text": None}
        return {"matched": True, "text": decode_speech(whisper_recognizer() or recognizer, samples)}


def decode_speech(recognizer, samples: list[float]) -> str:
    stream = recognizer.create_stream()
    stream.accept_waveform(SAMPLE_RATE, samples)
    recognizer.decode_stream(stream)
    return stream.result.text.strip()


@lru_cache(maxsize=1)
def keyword_engine():
    if not keyword_assets_available() or not importlib.util.find_spec("sentencepiece"):
        return None
    import sentencepiece
    import sherpa_onnx

    root = Path(settings.AETHER_VOICE_MODEL_PATH) / KWS_DIR
    encoder, decoder, joiner = (str(root / file) for file in KWS_NETWORKS)
    detector = sherpa_onnx.KeywordSpotter(
        tokens=str(root / "tokens.txt"),
        encoder=encoder,
        decoder=decoder,
        joiner=joiner,
        keywords_file=str(root / "keywords.txt"),
        keywords_threshold=0.20,
        max_active_paths=6,
    )
    tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(root / "bpe.model"))
    return detector, tokenizer


def detects_wake_phrase(samples: list[float], wake_phrase: str) -> bool:
    engine = keyword_engine()
    if engine is None:
        return False
    detector, tokenizer = engine
    phrase = " ".join(re.findall(r"[A-Z0-9]+", wake_phrase.upper()))
    if not phrase:
        return False
    phrases = [phrase]
    if phrase == "HEY AETHER":
        phrases = [
            f"{greeting} {name}"
            for greeting in ("HEY", "HELLO")
            for name in ("AETHER", "ETHER", "EITHER")
        ]
    keywords = "/".join(
        " ".join(tokenizer.encode(item, out_type=str)) + " @AETHER_WAKE" for item in phrases
    )
    try:
        stream = detector.create_stream(keywords)
    except ValueError:
        return False
    stream.accept_waveform(SAMPLE_RATE, samples + [0.0] * 10_000)
    stream.input_finished()
    while detector.is_ready(stream):
        detector.decode_stream(stream)
        result = detector.get_result(stream)
        if result == "AETHER_WAKE":
            return True
        if result:
            detector.reset_stream(stream)
    return False


def enroll_samples(first: bytes, second: bytes) -> list[list[float]]:
    with inference_lock:
        extractor, _ = engines()
        samples = [embedding(extractor, read_samples(clip, 2.5)) for clip in (first, second)]
    if similarity(*samples) < 0.50:
        raise AetherError(
            "VOICE_SAMPLES_MISMATCH",
            "The recordings did not match. Record both in the same quiet room.",
            422,
        )
    return samples


def transcribe_if_verified(
    audio: bytes, profiles: SpeakerTemplate, wake_phrase: str = "Hey Aether"
) -> str | None:
    samples = read_samples(audio, 0.85)
    with inference_lock:
        extractor, recognizer = engines()
        if not speaker_matches(extractor, samples, profiles):
            return None
        # Keep the fast English path for isolated wake phrases.
        text = decode_speech(recognizer, samples) if len(samples) <= 3 * SAMPLE_RATE else ""
        if (
            len(samples) <= 3 * SAMPLE_RATE
            and len(text.split()) <= 2
            and detects_wake_phrase(samples, wake_phrase)
        ):
            return wake_phrase
        upgraded = whisper_recognizer()
        if upgraded is None:
            return text if len(samples) <= 3 * SAMPLE_RATE else decode_speech(recognizer, samples)
        return decode_speech(upgraded, samples) or text


def is_short_wake_candidate(audio: bytes, wake_phrase: str) -> bool:
    try:
        samples = read_samples(audio, 0.85)
    except AetherError:
        return False
    if len(samples) > 3 * SAMPLE_RATE:
        return False
    with inference_lock:
        return detects_wake_phrase(samples, wake_phrase)


def prepare_voice(profile: SpeakerTemplate | None = None) -> None:
    with inference_lock:
        engines()
        keyword_engine()
        whisper_recognizer()
        if isinstance(profile, dict) and profile.get("version") == 2:
            secondary_extractor()
