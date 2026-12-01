"""Microphone capture with a simple energy-based voice activity detector.

Frames are 16-bit mono PCM at 16 kHz in 80 ms chunks (1280 samples), which is
exactly what openWakeWord wants and trivially resampled for Whisper (which
takes float32 at 16 kHz).
"""

from __future__ import annotations

import logging
import queue
import time
from typing import Iterator

import numpy as np

log = logging.getLogger(__name__)


def rms(frame: np.ndarray) -> float:
    """Root-mean-square level of an int16 frame, normalised to 0..1."""
    if frame.size == 0:
        return 0.0
    x = frame.astype(np.float32) / 32768.0
    return float(np.sqrt(np.mean(x * x)))


def list_input_devices() -> list[dict]:
    import sounddevice as sd

    out = []
    for i, d in enumerate(sd.query_devices()):
        if d.get("max_input_channels", 0) > 0:
            out.append({"index": i, "name": d["name"], "channels": d["max_input_channels"],
                        "default_samplerate": d.get("default_samplerate")})
    return out


def resolve_device(spec: str):
    """MIC_DEVICE may be an index, a name substring, or empty for the system default."""
    if not spec:
        return None
    if spec.isdigit():
        return int(spec)
    import sounddevice as sd

    for i, d in enumerate(sd.query_devices()):
        if d.get("max_input_channels", 0) > 0 and spec.lower() in d["name"].lower():
            return i
    raise ValueError(f"No input device matches '{spec}'. Run `daxton devices` to list them.")


class Microphone:
    def __init__(self, sample_rate: int = 16000, frame_ms: int = 80, device: str = "", on_frame=None):
        self.sample_rate = sample_rate
        self.frame_samples = int(sample_rate * frame_ms / 1000)
        self.device_spec = device
        self.on_frame = on_frame  # called with every int16 frame on the audio thread (keep it cheap)
        self._queue: queue.Queue[np.ndarray] = queue.Queue(maxsize=400)  # ~32 s of audio
        self._stream = None
        self.ambient_rms = 0.0
        self._vad = None
        self._vad_tried = False

    # ------------------------------------------------------------ speech test
    def speech_prob(self, frame: np.ndarray) -> float | None:
        """Silero VAD probability that this frame is speech (None when the model is unavailable)."""
        if not self._vad_tried:
            self._vad_tried = True
            try:
                from openwakeword.vad import VAD
                self._vad = VAD()
            except Exception as e:
                log.info("VAD unavailable (%s); using loudness only", e)
        if self._vad is None or len(frame) % 640:
            return None
        return float(self._vad.predict(frame, frame_size=640))

    def is_speech(self, frame: np.ndarray, level: float, loud_enough: float = 0.0, threshold: float = 0.5,
                  noise_factor: float = 1.5) -> bool:
        """Voice, not noise: the VAD must say speech AND it must stand out from the room's noise floor."""
        floor = max(loud_enough, self.ambient_rms * noise_factor)
        p = self.speech_prob(frame)
        if p is None:
            return level >= max(floor, 0.01)
        return p >= threshold and level >= floor

    def track_noise(self, frame: np.ndarray) -> None:
        """Follow the room's noise level from frames that are not speech (fans, street, music)."""
        level = rms(frame)
        self.ambient_rms = level if self.ambient_rms <= 0 else 0.97 * self.ambient_rms + 0.03 * level

    # ----------------------------------------------------------------- stream
    def start(self) -> None:
        if self._stream is not None:
            return
        import sounddevice as sd

        device = resolve_device(self.device_spec)

        def callback(indata, frames, time_info, status):  # noqa: ARG001
            if status:
                log.debug("mic status: %s", status)
            frame = indata[:, 0].copy()
            try:
                self._queue.put_nowait(frame)
            except queue.Full:
                pass  # drop audio rather than block the audio thread
            if self.on_frame is not None:
                try:
                    self.on_frame(frame)
                except Exception:  # a dashboard hiccup must never touch the audio path
                    pass

        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="int16",
            blocksize=self.frame_samples,
            device=device,
            callback=callback,
        )
        self._stream.start()
        log.info("microphone started (%s Hz, device=%s)", self.sample_rate, device if device is not None else "default")

    def stop(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def __enter__(self) -> "Microphone":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    # ----------------------------------------------------------------- frames
    def read_frame(self, timeout: float = 1.0) -> np.ndarray | None:
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def frames(self) -> Iterator[np.ndarray]:
        while True:
            f = self.read_frame()
            if f is not None:
                yield f

    def flush(self) -> None:
        """Discard buffered audio (e.g. what the mic heard while we were speaking)."""
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                return

    # -------------------------------------------------------------- utterance
    def calibrate(self, seconds: float = 0.6) -> float:
        """Measure ambient noise so thresholds adapt to the room."""
        self.flush()
        levels = []
        deadline = time.time() + seconds
        while time.time() < deadline:
            f = self.read_frame(timeout=0.5)
            if f is not None:
                levels.append(rms(f))
        self.ambient_rms = float(np.median(levels)) if levels else 0.0
        log.info("ambient noise rms=%.4f", self.ambient_rms)
        return self.ambient_rms

    def record_utterance(
        self,
        min_speech_rms: float = 0.010,
        silence_seconds: float = 1.2,
        max_seconds: float = 15.0,
        start_timeout: float = 8.0,
        pre_roll_frames: int = 12,  # keep the first syllable: speech is detected a few frames late
        hold=None,         # callable: True while push-to-talk is held -> never stop on silence
        release_stop=None,  # callable: True once push-to-talk was released after a hold -> stop now
    ) -> np.ndarray | None:
        """Wait for speech, record until `silence_seconds` of quiet, return float32 audio (or None on timeout)."""
        speech_threshold = max(min_speech_rms, self.ambient_rms * 3.0)
        silence_threshold = max(min_speech_rms * 0.6, self.ambient_rms * 1.8)
        use_vad = self.speech_prob(np.zeros(self.frame_samples, dtype=np.int16)) is not None
        frame_seconds = self.frame_samples / self.sample_rate

        pre_roll: list[np.ndarray] = []
        recorded: list[np.ndarray] = []
        started = False
        quiet_frames = 0
        deadline = time.time() + start_timeout
        max_frames = int(max_seconds / frame_seconds)
        needed_quiet = max(1, int(silence_seconds / frame_seconds))
        # still formulating (under 1.2 s of speech so far): allow a longer pause before deciding you finished
        needed_quiet_short = max(needed_quiet, int(1.6 / frame_seconds))
        speech_frames = 0
        held = lambda: bool(hold and hold())
        released = lambda: bool(release_stop and release_stop())

        while True:
            f = self.read_frame(timeout=0.5)
            if released():
                break
            if f is None:
                if not started and time.time() > deadline and not held():
                    return None
                continue
            level = rms(f)
            if not started:
                pre_roll.append(f)
                if len(pre_roll) > pre_roll_frames:
                    pre_roll.pop(0)
                if (self.is_speech(f, level, min_speech_rms * 0.5) if use_vad else level >= speech_threshold):
                    started = True
                    recorded.extend(pre_roll)
                elif time.time() > deadline and not held():
                    return None
                continue
            recorded.append(f)
            # hysteresis: easier to stay in speech (0.3) than to enter it (0.5), so soft endings and short pauses don't cut you off
            if (not self.is_speech(f, level, threshold=0.3, noise_factor=1.2) if use_vad else level < silence_threshold):
                quiet_frames += 1
                limit = needed_quiet_short if speech_frames * frame_seconds < 1.2 else needed_quiet
                if quiet_frames >= limit and not held():
                    break
            else:
                quiet_frames = 0
                speech_frames += 1
            if len(recorded) >= max_frames:
                break

        if not recorded:
            return None
        audio = np.concatenate(recorded).astype(np.float32) / 32768.0
        log.info("utterance: %.1fs", len(audio) / self.sample_rate)
        return audio
