from __future__ import annotations

from enum import IntEnum

from pydantic import BaseModel, ConfigDict


class CardRarity(IntEnum):
    COMMON = 0
    UNCOMMON = 1
    RARE = 2
    EPIC = 3
    LEGENDARY = 4

    @property
    def label(self) -> str:
        return self.name.title()

    @property
    def css_class(self) -> str:
        return f"rarity-{self.name.lower()}"


class Card(BaseModel):
    model_config = ConfigDict(frozen=True)

    rarity: CardRarity
    finish: str = "normal"
    name: str
    attack: int
    defense: int
    credit_value: int
    symbol: str
    illustration: tuple[str, str, str]


class OpenResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    cards: tuple[Card, ...]
    total_credits: int
    pack_size: int
    pack_cost: int