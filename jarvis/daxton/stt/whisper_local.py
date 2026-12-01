"""Local speech-to-text with faster-whisper (CTranslate2). Free, offline, runs well on Apple Silicon."""

from __future__ import annotations

import re
import logging
from pathlib import Path

import numpy as np

from . import Transcriber, clean_transcript

log = logging.getLogger(__name__)


def model_is_cached(model_name: str) -> bool:
    """True if the faster-whisper weights are already in the Hugging Face cache."""
    cache = Path.home() / ".cache" / "huggingface" / "hub"
    return any(cache.glob(f"models--*faster-whisper-{model_name}*")) if cache.is_dir() else False


# Biases Whisper toward the assistant's name and typical commands.
_PROMPT = "Hey Jarvis, abre Codex. Hey Jarvis, abre la calculadora. Jarvis, busca en internet el clima en Bucaramanga. Jarvis, abre el Bloc de notas, Chrome, Spotify y YouTube."


class WhisperTranscriber(Transcriber):
    name = "whisper"

    def __init__(self, model: str = "base.en", device: str = "cpu", compute_type: str = "int8", language: str = "en"):
        from faster_whisper import WhisperModel

        log.info("loading faster-whisper %s (%s, %s)", model, device, compute_type)
        self.model_name = model
        self.language = language or None
        self.model = WhisperModel(model, device=device, compute_type=compute_type)
        self.hotwords = _hotwords()

    def transcribe(self, audio: np.ndarray, sample_rate: int) -> str:
        if sample_rate != 16000:
            audio = _resample(audio, sample_rate, 16000)
        audio = audio.astype(np.float32)
        peak = float(np.abs(audio).max()) if len(audio) else 0.0
        if 0.005 < peak < 0.9:  # quiet laptop mics: normalise so Whisper hears it clearly
            audio = audio * (0.9 / peak)
        segments, _info = self.model.transcribe(
            audio,
            language=self.language,
            beam_size=5,
            initial_prompt=_PROMPT if self.language == "es" else None,
            hotwords=self.hotwords or None,
            vad_filter=True,
            without_timestamps=True,
            condition_on_previous_text=False,
        )
        text = " ".join(s.text.strip() for s in segments)
        return _fix_names(_dedupe(clean_transcript(text)))

    def describe(self) -> str:
        return f"faster-whisper {self.model_name}"


def _resample(audio: np.ndarray, src: int, dst: int) -> np.ndarray:
    n = int(len(audio) * dst / src)
    x_old = np.linspace(0, 1, len(audio), endpoint=False)
    x_new = np.linspace(0, 1, n, endpoint=False)
    return np.interp(x_new, x_old, audio).astype(np.float32)


def _dedupe(text: str) -> str:
    """Whisper sometimes loops: 'Ey pie de cuesta. Ey pie de cuesta' -> 'Ey pie de cuesta'."""
    parts = [x.strip() for x in text.replace("?", ".").replace("!", ".").split(".") if x.strip()]
    if len(parts) >= 2 and len(set(p.lower() for p in parts)) == 1:
        return parts[0]
    return text


_CORE_WORDS = ["Jarvis", "Codex", "Claude", "ChatGPT", "Gemini", "Spotify", "YouTube", "WhatsApp", "Chrome", "Visual Studio Code",
               "Bloc de notas", "calculadora", "Piedecuesta", "Bucaramanga"]


def _hotwords() -> str:
    """Names Whisper should expect: a fixed core plus the apps installed on this PC (kept short: it eats prompt space)."""
    words = list(_CORE_WORDS)
    try:
        from ..skills.apps import _win_start_apps
        words += [n for n in sorted(_win_start_apps(), key=len) if len(n) <= 22 and n not in words and not re.search(r'readme|license|uninstall|help|saves|sadp', n, re.I)][:12]
    except Exception:
        pass
    return ", ".join(words)[:400]


# Whisper turns the unknown word "Codex" into these; map them back.
_FIXES = [(re.compile(r"\bcod[eé]c?s?\s+de\s+chat\s?gpt\b|\bcodecs\b|\bcódecs?\b|\bcódex\b", re.I), "Codex")]  # singular "codec" stays


def _fix_names(text: str) -> str:
    for pattern, repl in _FIXES:
        text = pattern.sub(repl, text)
    return text
