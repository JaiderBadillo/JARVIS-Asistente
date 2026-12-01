"""Microsoft Edge neural voices (free, no key, needs internet): natural Spanish, e.g. es-CO-GonzaloNeural.

The text is sent to Microsoft's read-aloud service. If it fails (offline, blocked) the Windows SAPI voice speaks.
"""

from __future__ import annotations

import asyncio
import logging

from ..audio.player import play_pcm16_bytes
from . import Speaker, clean_for_speech

log = logging.getLogger(__name__)
RATE = 24000


def synthesize(text: str, voice: str, rate: str = "+0%") -> bytes:
    """Text -> 16-bit mono PCM at 24 kHz."""
    import edge_tts
    import miniaudio

    async def fetch() -> bytes:
        mp3 = bytearray()
        async for chunk in edge_tts.Communicate(text, voice, rate=rate).stream():
            if chunk["type"] == "audio":
                mp3.extend(chunk["data"])
        return bytes(mp3)

    mp3 = asyncio.run(fetch())
    decoded = miniaudio.decode(mp3, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1, sample_rate=RATE)
    return decoded.samples.tobytes()


class EdgeSpeaker(Speaker):
    name = "edge"

    def __init__(self, voice: str = "es-CO-GonzaloNeural", rate: str = "+0%"):
        self.voice = voice
        self.rate = rate
        self._fallback = None

    def say(self, text: str) -> None:
        text = clean_for_speech(text)
        if not text:
            return
        try:
            pcm = synthesize(text, self.voice, self.rate)
        except Exception as e:
            log.warning("edge voice failed (%s); using the Windows voice", e)
            if self._fallback is None:
                from .windows_sapi import SapiSpeaker
                self._fallback = SapiSpeaker()
            self._fallback.silent = self.silent
            self._fallback.say(text)
            return
        on_chunk = (lambda data: self.on_chunk(data, RATE)) if self.on_chunk else None
        play_pcm16_bytes(pcm, RATE, on_chunk=on_chunk, silent=self.silent)

    def stop(self) -> None:
        if self._fallback is not None:
            self._fallback.stop()
        super().stop()

    def describe(self) -> str:
        return f"Edge neural voice ({self.voice})"
