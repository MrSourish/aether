import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from app.core.exceptions import AetherError
from app.voice.windows_tts import render_speech as render_windows_speech


def render_speech(text: str, language: str, gender: str) -> bytes:
    if os.name == "nt":
        return render_windows_speech(text, language, gender)

    executable = shutil.which("espeak-ng")
    if executable is None:
        raise AetherError("LOCAL_TTS_UNAVAILABLE", "Local speech synthesis is unavailable.", 503)

    voice = "hi" if language == "hi-IN" else "en-us"
    variant = "f2" if gender == "female" else "m2"
    try:
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "speech.wav"
            subprocess.run(
                [executable, "-b", "1", "-v", f"{voice}+{variant}", "-w", str(output), "--stdin"],
                input=text.encode("utf-8"),
                capture_output=True,
                timeout=15,
                check=True,
            )
            waveform = output.read_bytes()
    except (OSError, subprocess.SubprocessError) as error:
        raise AetherError("LOCAL_TTS_UNAVAILABLE", "Could not render local speech.", 503) from error

    if not waveform.startswith(b"RIFF") or waveform[8:12] != b"WAVE":
        raise AetherError("LOCAL_TTS_UNAVAILABLE", "Could not render playable local speech.", 503)
    return waveform
