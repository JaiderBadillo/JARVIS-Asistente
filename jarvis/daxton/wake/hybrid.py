"""Two-stage wake detection that works with a Spanish accent.

1. openWakeWord "hey_jarvis" scores every 80 ms frame (cheap, English-trained: often misses "Jarvis" said in Spanish).
2. Name spotting on short bursts: a burst of speech of at most MAX_BURST seconds, bounded by silence, is
   transcribed locally with Whisper and checked for the name. Longer talk in the room is never transcribed,
   and nothing leaves the computer until the name is heard.

When the burst already carries the command ("Jarvis, abre Codex") it is kept in `pending_text` so the assistant
answers without recording again; when it was just the name, `needs_ack` asks the assistant for a short beep.
"""

from __future__ import annotations

import logging
import time

import numpy as np

from ..audio.mic import Microphone, rms
from . import WakeDetector, talk_requested
from .names import contains_name, strip_name

log = logging.getLogger(__name__)

MAX_BURST = 4.0     # seconds: longer speech is ignored without transcribing
MIN_BURST = 0.25    # seconds: shorter is a click or a cough
END_SILENCE = 0.4   # seconds of non-speech that close a burst


class HybridWake(WakeDetector):
    name = "wakeword"

    def __init__(self, mic: Microphone, transcriber, settings, wake_word: str = "hey_jarvis", threshold: float = 0.5):
        self.mic = mic
        self.transcriber = transcriber
        self.settings = settings
        self.threshold = threshold
        self.oww = None
        try:
            from .oww import OpenWakeWordDetector
            self.oww = OpenWakeWordDetector(mic, wake_word, threshold)
        except Exception as e:  # openWakeWord missing or broken: name spotting alone still works
            log.warning("openWakeWord unavailable (%s); using name spotting only", e)
        self.is_muted = lambda: False  # set by the assistant
        self.pending_text = ""
        self.needs_ack = False

    def _spot(self, frames: list[np.ndarray]) -> bool:
        audio = np.concatenate(frames).astype(np.float32) / 32768.0
        text = self.transcriber.transcribe(audio, self.mic.sample_rate)
        s = self.settings
        if not text or not contains_name(text, s.assistant_name, s.aliases):
            return False
        command = strip_name(text, s.assistant_name, s.aliases)
        # "Hey Jarvis" alone leaves a greeting or nothing: wait for the command after a beep
        self.pending_text = "" if len(command.split()) <= 1 else command
        self.needs_ack = not self.pending_text
        log.info("name spotted: %r -> command %r", text, self.pending_text)
        return True

    def wait(self, stop_event, talk_event=None) -> bool:
        self.pending_text, self.needs_ack = "", False
        if self.oww is not None:
            self.oww.model.reset()
        self.mic.flush()
        frame_s = self.mic.frame_samples / self.mic.sample_rate
        burst: list[np.ndarray] = []
        quiet = 0
        prev = None
        while not stop_event.is_set():
            if talk_requested(talk_event):
                return True
            if self.is_muted():
                self.mic.flush()
                burst, quiet = [], 0
                time.sleep(0.2)
                continue
            frame = self.mic.read_frame(timeout=0.5)
            if frame is None:
                continue
            if self.oww is not None:
                score = float(self.oww.model.predict(frame)[self.oww._key])
                if score >= self.threshold:
                    log.info("wake word detected (score=%.2f)", score)
                    self.oww.model.reset()
                    self.needs_ack = True
                    return True
            speech = self.mic.is_speech(frame, rms(frame))
            if not speech:
                self.mic.track_noise(frame)
            if speech:
                if not burst and prev is not None:
                    burst.append(prev)
                burst.append(frame)
                quiet = 0
            elif burst:
                burst.append(frame)
                quiet += 1
                if quiet * frame_s >= END_SILENCE:
                    length = (len(burst) - quiet) * frame_s
                    if MIN_BURST <= length <= MAX_BURST and self._spot(burst):
                        return True
                    burst, quiet = [], 0
            prev = frame
            if burst and len(burst) * frame_s > MAX_BURST + END_SILENCE:
                burst, quiet = [], 0  # long talk: drop it untranscribed
        return False

    def describe(self) -> str:
        return f"'Jarvis' (hey_jarvis model {self.threshold} + name spotting on short phrases)"
