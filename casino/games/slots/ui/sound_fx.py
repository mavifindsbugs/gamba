from __future__ import annotations

import math
from array import array
from typing import Any


def _tone(
    frequency_hz: float,
    duration_s: float,
    sample_rate: int,
    volume: float,
    decay: float,
) -> array[int]:
    total_samples = max(1, int(sample_rate * duration_s))
    samples = array("h")
    amp = int(32767 * max(0.0, min(1.0, volume)))

    for i in range(total_samples):
        t = i / sample_rate
        envelope = math.exp(-decay * (i / total_samples))
        sample = int(math.sin(2.0 * math.pi * frequency_hz * t) * amp * envelope)
        samples.append(sample)

    return samples


def _silence(duration_s: float, sample_rate: int) -> array[int]:
    return array("h", [0] * max(1, int(sample_rate * duration_s)))


def _build_clip(parts: list[array[int]]) -> bytes:
    clip = array("h")
    for part in parts:
        clip.extend(part)
    return clip.tobytes()


def _mix(parts: list[array[int]]) -> array[int]:
    if not parts:
        return array("h")

    mixed = array("h", [0] * max(len(part) for part in parts))
    for idx in range(len(mixed)):
        sample = sum(part[idx] for part in parts if idx < len(part))
        mixed[idx] = max(-32767, min(32767, sample))

    return mixed


class SlotSoundFx:
    SAMPLE_RATE = 22_050

    def __init__(self) -> None:
        self._pygame: Any | None = None
        self._enabled = False
        self._initialized = False
        self._loop_channel: Any | None = None
        self._reel_spin_channels: list[Any] = []
        self._reel_stop_channels: list[Any] = []
        self._feature_channel: Any | None = None
        self._sounds: dict[str, Any] = {}

    def spin_start(self) -> None:
        self._play("spin_start")

    def spin_loop(self) -> None:
        if not self._ensure_ready() or self._loop_channel is None:
            return
        sound = self._sounds.get("spin_loop")
        if sound is None:
            return
        if not self._loop_channel.get_busy():
            self._loop_channel.play(sound, loops=-1)

    def stop_spin_loop(self) -> None:
        if not self._initialized:
            return
        if self._loop_channel is not None:
            self._loop_channel.stop()

    def reel_spin(self, reel_index: int) -> None:
        clip_name = "reel_spin_a" if reel_index % 2 == 0 else "reel_spin_b"
        if not self._ensure_ready():
            return
        if self._reel_spin_channels:
            ch = self._reel_spin_channels[reel_index % len(self._reel_spin_channels)]
            self._play_on_channel(clip_name, ch)
            return
        self._play(clip_name)

    def reel_stop(self, reel_index: int) -> None:
        clip_name = "reel_stop_a" if reel_index % 2 == 0 else "reel_stop_b"
        if not self._ensure_ready():
            return
        if self._reel_stop_channels:
            ch = self._reel_stop_channels[reel_index % len(self._reel_stop_channels)]
            self._play_on_channel(clip_name, ch)
            return
        self._play(clip_name)

    def win(self, *, big: bool) -> None:
        self._play("win_big" if big else "win")

    def feature_trigger(self) -> None:
        if not self._ensure_ready():
            return
        if self._feature_channel is not None:
            self._play_on_channel("feature_trigger", self._feature_channel)
            return
        self._play("feature_trigger")

    def _play(self, clip_name: str) -> None:
        if not self._ensure_ready():
            return

        sound = self._sounds.get(clip_name)
        if sound is None:
            return

        try:
            sound.play()
        except Exception:
            self._enabled = False

    def _play_on_channel(self, clip_name: str, channel: Any) -> None:
        sound = self._sounds.get(clip_name)
        if sound is None:
            return

        try:
            channel.play(sound)
        except Exception:
            self._enabled = False

    def _ensure_ready(self) -> bool:
        if self._initialized:
            return self._enabled

        self._initialized = True
        try:
            import pygame  # Local import avoids startup penalty for non-audio paths.

            self._pygame = pygame
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=self.SAMPLE_RATE, size=-16, channels=1)
            pygame.mixer.set_num_channels(24)
            self._loop_channel = pygame.mixer.Channel(0)
            self._reel_spin_channels = [pygame.mixer.Channel(i) for i in range(1, 9)]
            self._reel_stop_channels = [pygame.mixer.Channel(i) for i in range(9, 17)]
            self._feature_channel = pygame.mixer.Channel(17)
            self._sounds = self._build_sounds(pygame)
            self._enabled = True
        except Exception:
            self._enabled = False

        return self._enabled

    def _build_sounds(self, pygame: Any) -> dict[str, Any]:
        sr = self.SAMPLE_RATE
        clip_data = {
            "spin_start": _build_clip(
                [
                    _tone(190.0, 0.08, sr, 0.26, 1.4),
                    _silence(0.02, sr),
                    _tone(150.0, 0.10, sr, 0.30, 1.2),
                ]
            ),
            "reel_stop_a": _build_clip([_tone(420.0, 0.06, sr, 0.24, 5.8)]),
            "reel_stop_b": _build_clip([_tone(500.0, 0.055, sr, 0.22, 6.0)]),
            "spin_loop": _build_clip([_tone(145.0, 0.12, sr, 0.12, 0.8)]),
            "reel_spin_a": _build_clip([_tone(320.0, 0.04, sr, 0.08, 7.0)]),
            "reel_spin_b": _build_clip([_tone(360.0, 0.035, sr, 0.08, 7.5)]),
            "win": _build_clip(
                [
                    _mix(
                        [
                            _tone(659.25, 0.08, sr, 0.16, 2.9),
                            _tone(987.77, 0.08, sr, 0.08, 3.2),
                        ]
                    ),
                    _silence(0.015, sr),
                    _mix(
                        [
                            _tone(830.61, 0.10, sr, 0.18, 2.6),
                            _tone(1244.51, 0.10, sr, 0.09, 2.8),
                        ]
                    ),
                    _silence(0.015, sr),
                    _mix(
                        [
                            _tone(987.77, 0.16, sr, 0.22, 2.2),
                            _tone(1479.98, 0.16, sr, 0.10, 2.4),
                        ]
                    ),
                ]
            ),
            "win_big": _build_clip(
                [
                    _mix(
                        [
                            _tone(261.63, 0.10, sr, 0.12, 2.5),
                            _tone(523.25, 0.10, sr, 0.18, 2.2),
                        ]
                    ),
                    _silence(0.02, sr),
                    _mix(
                        [
                            _tone(329.63, 0.10, sr, 0.12, 2.4),
                            _tone(659.25, 0.10, sr, 0.18, 2.1),
                        ]
                    ),
                    _silence(0.02, sr),
                    _mix(
                        [
                            _tone(392.0, 0.12, sr, 0.12, 2.3),
                            _tone(783.99, 0.12, sr, 0.20, 2.0),
                            _tone(1174.66, 0.12, sr, 0.08, 2.3),
                        ]
                    ),
                    _silence(0.02, sr),
                    _mix(
                        [
                            _tone(523.25, 0.22, sr, 0.14, 1.9),
                            _tone(783.99, 0.22, sr, 0.22, 1.8),
                            _tone(1046.5, 0.22, sr, 0.10, 2.0),
                        ]
                    ),
                ]
            ),
            "feature_trigger": _build_clip(
                [
                    _mix(
                        [
                            _tone(392.0, 0.08, sr, 0.13, 2.9),
                            _tone(587.33, 0.08, sr, 0.09, 3.0),
                        ]
                    ),
                    _silence(0.02, sr),
                    _mix(
                        [
                            _tone(523.25, 0.08, sr, 0.16, 2.6),
                            _tone(783.99, 0.08, sr, 0.11, 2.8),
                        ]
                    ),
                    _silence(0.02, sr),
                    _mix(
                        [
                            _tone(659.25, 0.10, sr, 0.19, 2.3),
                            _tone(987.77, 0.10, sr, 0.13, 2.5),
                        ]
                    ),
                    _silence(0.02, sr),
                    _mix(
                        [
                            _tone(783.99, 0.11, sr, 0.20, 2.2),
                            _tone(1174.66, 0.11, sr, 0.14, 2.4),
                        ]
                    ),
                    _silence(0.02, sr),
                    _mix(
                        [
                            _tone(659.25, 0.08, sr, 0.15, 2.5),
                            _tone(1318.51, 0.08, sr, 0.09, 2.8),
                        ]
                    ),
                    _silence(0.018, sr),
                    _mix(
                        [
                            _tone(880.0, 0.10, sr, 0.19, 2.3),
                            _tone(1320.0, 0.10, sr, 0.13, 2.5),
                        ]
                    ),
                    _silence(0.02, sr),
                    _mix(
                        [
                            _tone(1046.5, 0.20, sr, 0.24, 1.9),
                            _tone(1567.98, 0.20, sr, 0.16, 2.1),
                            _tone(2093.0, 0.20, sr, 0.06, 2.2),
                        ]
                    ),
                    _silence(0.015, sr),
                    _mix(
                        [
                            _tone(1318.51, 0.24, sr, 0.16, 1.8),
                            _tone(1760.0, 0.24, sr, 0.10, 2.0),
                        ]
                    ),
                ]
            ),
        }
        return {name: pygame.mixer.Sound(buffer=data) for name, data in clip_data.items()}