from __future__ import annotations

from pydantic import BaseModel, field_validator

from casino.games.slots.domain.symbols import SymbolId

GridPosition = tuple[int, int]


class WeightedSymbol(BaseModel, frozen=True):
    symbol: SymbolId
    weight: int
    payout_multiplier: int
    display_glyph: str
    fallback_glyph: str


class Payline(BaseModel, frozen=True):
    index: int
    positions: tuple[GridPosition, ...]


class SlotMachineConfig(BaseModel, frozen=True):
    name: str
    rows: int
    cols: int
    symbols: tuple[WeightedSymbol, ...]
    paylines: tuple[Payline, ...]
    min_bet: int = 25
    max_bet: int = 500
    bet_step: int = 25
    big_win_threshold: int = 24

    @field_validator("symbols")
    @classmethod
    def at_least_one_symbol(cls, v: tuple[WeightedSymbol, ...]) -> tuple[WeightedSymbol, ...]:
        if not v:
            raise ValueError("machine must define at least one symbol")
        return v

    @field_validator("paylines")
    @classmethod
    def at_least_one_payline(cls, v: tuple[Payline, ...]) -> tuple[Payline, ...]:
        if not v:
            raise ValueError("machine must define at least one payline")
        return v

    def symbol_by_id(self, symbol_id: SymbolId) -> WeightedSymbol:
        for s in self.symbols:
            if s.symbol == symbol_id:
                return s
        raise KeyError(symbol_id)

    @property
    def symbol_ids(self) -> tuple[SymbolId, ...]:
        return tuple(s.symbol for s in self.symbols)

    @property
    def weights(self) -> tuple[int, ...]:
        return tuple(s.weight for s in self.symbols)
