import json
import os
import subprocess
from pathlib import Path

from app.core.exceptions import AetherError

SYNTHESIZE = r"""
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Speech
$request = [Console]::In.ReadToEnd() | ConvertFrom-Json
$speaker = [System.Speech.Synthesis.SpeechSynthesizer]::new()
$wave = [System.IO.MemoryStream]::new()
try {
    $language = $request.language.Split('-')[0]
    $voices = @($speaker.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq $language
    })
    if ($voices.Count -eq 0) { exit 3 }
    $preferred = $voices | Where-Object { $_.VoiceInfo.Gender.ToString() -eq $request.gender } | Select-Object -First 1
    if (-not $preferred) { $preferred = $voices[0] }
    $speaker.SelectVoice($preferred.VoiceInfo.Name)
    $speaker.SetOutputToWaveStream($wave)
    $speaker.Speak([string]$request.text)
    $speaker.SetOutputToNull()
    $output = [Console]::OpenStandardOutput()
    $wave.Position = 0
    $wave.CopyTo($output)
    $output.Flush()
} finally {
    $speaker.Dispose()
    $wave.Dispose()
}
"""


def render_speech(text: str, language: str, gender: str) -> bytes:
    executable = (
        Path(os.environ.get("SystemRoot", r"C:\Windows"))
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    if os.name != "nt" or not executable.is_file():
        raise AetherError(
            "LOCAL_TTS_UNAVAILABLE", "Windows local speech is unavailable on this server.", 503
        )
    try:
        result = subprocess.run(
            [str(executable), "-NoProfile", "-NonInteractive", "-Command", SYNTHESIZE],
            input=json.dumps({"text": text, "language": language, "gender": gender}).encode(
                "utf-8"
            ),
            capture_output=True,
            timeout=15,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise AetherError(
            "LOCAL_TTS_UNAVAILABLE", "Windows could not render the audio.", 503
        ) from error
    if result.returncode == 3:
        raise AetherError(
            "LOCAL_TTS_VOICE_MISSING", "Install a Windows voice for this language.", 503
        )
    if result.returncode or not result.stdout.startswith(b"RIFF") or result.stdout[8:12] != b"WAVE":
        raise AetherError("LOCAL_TTS_UNAVAILABLE", "Windows could not render playable audio.", 503)
    return result.stdout
