"""Download the pinned local voice assets with python -m app.voice.setup."""

import hashlib
import shutil
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from app.core.config import settings
from app.voice.local import (
    ASR_DIR,
    ASR_FILES,
    KWS_DIR,
    KWS_FILES,
    SECONDARY_SPEAKER_FILE,
    WHISPER_DIR,
    WHISPER_FILES,
    keyword_assets_available,
    secondary_speaker_available,
    voice_available,
    whisper_assets_available,
)

RELEASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download"
SPEAKER = f"{RELEASE}/speaker-recongition-models/3dspeaker_speech_eres2net_sv_en_voxceleb_16k.onnx"
RECOGNIZER = f"{RELEASE}/asr-models/{ASR_DIR}.tar.bz2"
KEYWORDS = f"{RELEASE}/kws-models/{KWS_DIR}.tar.bz2"
SPEAKER_RESNET = f"{RELEASE}/speaker-recongition-models/wespeaker_en_voxceleb_resnet34_LM.onnx"
WHISPER = "https://huggingface.co/csukuangfj/sherpa-onnx-whisper-base/resolve/main"
WHISPER_HASHES = (
    "0b8fb1304b6109976038efff5ace81720e00386f3ff6b54ee8c75291ca0a1e11",
    "9759d217388a01b3a4c7c15533201067b48ae819c4daaafc8624e64b9409dc02d",
    "b34b360dbb493e781e479794586d661700670d65564001f23024971d1f2fa126",
)


def checked_download(url: str, destination: Path, expected: str) -> None:
    with urlopen(url, timeout=90) as source, destination.open("wb") as output:
        shutil.copyfileobj(source, output)
    with destination.open("rb") as downloaded:
        actual = hashlib.file_digest(downloaded, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Checksum mismatch for {url.rsplit('/', 1)[-1]}")


def install_archive(
    root: Path, work: Path, name: str, files: tuple[str, ...], url: str, checksum: str
) -> None:
    archive = work / f"{name}.tar.bz2"
    checked_download(url, archive, checksum)
    staged = work / name
    staged.mkdir()
    with tarfile.open(archive) as bundle:
        for filename in files:
            member = bundle.getmember(f"{name}/{filename}")
            source = bundle.extractfile(member) if member.isfile() else None
            if source is None:
                raise ValueError(f"Missing regular model file {filename}")
            with source, (staged / filename).open("wb") as output:
                shutil.copyfileobj(source, output)
    destination = root / name
    destination.mkdir(exist_ok=True)
    for filename in files:
        (staged / filename).replace(destination / filename)


def main() -> None:
    has_voice = voice_available()
    has_keywords = keyword_assets_available()
    has_secondary = secondary_speaker_available()
    has_whisper = whisper_assets_available()
    if has_voice and has_keywords and has_secondary and has_whisper:
        print("Local voice models are installed.")
        return
    root = Path(settings.AETHER_VOICE_MODEL_PATH)
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root) as temporary:
        work = Path(temporary)
        if not has_voice:
            speaker = work / "speaker.onnx"
            checked_download(
                SPEAKER,
                speaker,
                "c4947caf150b8502fdd75bbe4089b971ab1ec42e90ee3ba547faca2cde44d9ee",
            )
            install_archive(
                root,
                work,
                ASR_DIR,
                ASR_FILES,
                RECOGNIZER,
                "d5fe6ec4334fef36255b2a4010412cad4c007e33103fec62fb5d17cad88086f2",
            )
            speaker.replace(root / "speaker.onnx")
        if not has_keywords:
            install_archive(
                root,
                work,
                KWS_DIR,
                KWS_FILES,
                KEYWORDS,
                "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a",
            )
        if not has_secondary:
            staged = work / SECONDARY_SPEAKER_FILE
            checked_download(
                SPEAKER_RESNET,
                staged,
                "ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b",
            )
            staged.replace(root / SECONDARY_SPEAKER_FILE)
        if not has_whisper:
            destination = root / WHISPER_DIR
            destination.mkdir(exist_ok=True)
            for filename, checksum in zip(WHISPER_FILES, WHISPER_HASHES, strict=True):
                staged = work / filename
                checked_download(f"{WHISPER}/{filename}", staged, checksum)
                staged.replace(destination / filename)
    print("Local voice models are installed.")


if __name__ == "__main__":
    main()
