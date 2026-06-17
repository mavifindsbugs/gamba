from __future__ import annotations

from typing import Any

from gamba.games.cards.domain.models import CardRarity
from gamba.games.slots.ui.sound_fx import _build_clip, _mix, _silence, _tone


class CardSoundFx:
    SAMPLE_RATE = 22_050

    def __init__(self) -> None:
        self._pygame: Any | None = None
        self._enabled = False
        self._initialized = False
        self._sounds: dict[str, Any] = {}
        self._channels: list[Any] = []

    def pack_open(self) -> None:
        self._play("pack_open", channel_index=0)

    def card_flip(self) -> None:
        self._play("card_flip", channel_index=1)

    def reveal_rarity(self, rarity: CardRarity) -> None:
        clip_name = {
            CardRarity.COMMON: "reveal_common",
            CardRarity.UNCOMMON: "reveal_uncommon",
            CardRarity.RARE: "reveal_rare",
            CardRarity.EPIC: "reveal_epic",
            CardRarity.LEGENDARY: "reveal_legendary",
        }[rarity]
        self._play(clip_name, channel_index=2)

    def big_win(self) -> None:
        self._play("big_win", channel_index=3)

    def _play(self, clip_name: str, *, channel_index: int) -> None:
        if not self._ensure_ready():
            return

        sound = self._sounds.get(clip_name)
        if sound is None:
            return

        try:
            if self._channels:
                self._channels[channel_index % len(self._channels)].play(sound)
            else:
                sound.play()
        except Exception:
            self._enabled = False

    def _ensure_ready(self) -> bool:
        if self._initialized:
            return self._enabled

        self._initialized = True
        try:
            import pygame

            self._pygame = pygame
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(frequency=self.SAMPLE_RATE, size=-16, channels=1)
            pygame.mixer.set_num_channels(8)
            self._channels = [pygame.mixer.Channel(index) for index in range(8)]
            self._sounds = self._build_sounds(pygame)
            self._enabled = True
        except Exception:
            self._enabled = False

        return self._enabled

    def _build_sounds(self, pygame: Any) -> dict[str, Any]:
        sr = self.SAMPLE_RATE
        clip_data = {
            "pack_open": _build_clip(
                [
                    _mix([
                        _tone(180.0, 0.07, sr, 0.16, 1.4),
                        _tone(240.0, 0.07, sr, 0.08, 1.5),
                    ]),
                    _silence(0.015, sr),
                    _mix([
                        _tone(220.0, 0.10, sr, 0.20, 1.4),
                        _tone(330.0, 0.10, sr, 0.10, 1.5),
                    ]),
                ]
            ),
            "card_flip": _build_clip([
                _tone(620.0, 0.03, sr, 0.16, 6.0),
                _tone(760.0, 0.05, sr, 0.14, 5.0),
            ]),
            "reveal_common": _build_clip([_tone(440.0, 0.07, sr, 0.18, 3.5)]),
            "reveal_uncommon": _build_clip([_tone(523.25, 0.08, sr, 0.18, 3.2)]),
            "reveal_rare": _build_clip([
                _mix([
                    _tone(659.25, 0.09, sr, 0.16, 3.0),
                    _tone(987.77, 0.09, sr, 0.08, 3.0),
                ])
            ]),
            "reveal_epic": _build_clip([
                _mix([
                    _tone(783.99, 0.12, sr, 0.18, 2.7),
                    _tone(1174.66, 0.12, sr, 0.10, 2.7),
                ])
            ]),
            "reveal_legendary": _build_clip(
                [
                    _mix([
                        _tone(659.25, 0.10, sr, 0.14, 2.7),
                        _tone(987.77, 0.10, sr, 0.10, 2.7),
                    ]),
                    _silence(0.02, sr),
                    _mix([
                        _tone(880.0, 0.16, sr, 0.18, 2.4),
                        _tone(1318.51, 0.16, sr, 0.10, 2.4),
                    ]),
                ]
            ),
            "big_win": _build_clip(
                [
                    _mix([
                        _tone(392.0, 0.10, sr, 0.14, 2.4),
                        _tone(587.33, 0.10, sr, 0.08, 2.4),
                    ]),
                    _silence(0.02, sr),
                    _mix([
                        _tone(523.25, 0.14, sr, 0.16, 2.2),
                        _tone(783.99, 0.14, sr, 0.10, 2.2),
                    ]),
                    _silence(0.02, sr),
                    _mix([
                        _tone(659.25, 0.18, sr, 0.18, 2.0),
                        _tone(987.77, 0.18, sr, 0.12, 2.0),
                    ]),
                ]
            ),
        }
        return {name: pygame.mixer.Sound(buffer=data) for name, data in clip_data.items()}