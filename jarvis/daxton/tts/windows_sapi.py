"""Windows built-in voices (System.Speech / SAPI5) via PowerShell: free, offline, no extra packages."""

from __future__ import annotations

import subprocess

from . import Speaker, clean_for_speech

_PS = "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Speak([Console]::In.ReadToEnd())"


class SapiSpeaker(Speaker):
    name = "sapi"
    _proc = None

    def say(self, text: str) -> None:
        text = clean_for_speech(text)
        if not text or self.silent:
            return
        self._proc = subprocess.Popen(["powershell", "-NoProfile", "-Command", _PS], stdin=subprocess.PIPE, text=True)
        try:
            self._proc.communicate(text, timeout=120)
        finally:
            self._proc = None

    def stop(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()

    def describe(self) -> str:
        return "Windows SAPI voice"
