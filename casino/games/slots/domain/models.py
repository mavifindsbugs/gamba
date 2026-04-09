from __future__ import annotations

from pydantic import BaseModel, Field

from casino.games.slots.domain.symbols import SymbolId

Grid = tuple[tuple[SymbolId, ...], ...]


class WinLine(BaseModel, frozen=True):
    symbol: SymbolId
    payline_index: int
    match_count: int
    multiplier: int


class SpinResult(BaseModel, frozen=True):
    grid: Grid
    wins: tuple[WinLine, ...]
    total_multiplier: int
    free_spins_awarded: int = 0
    feature_states: dict[str, dict[str, str | int | bool]] = Field(default_factory=dict)
    bonus_triggered: bool = False
    bonus_payout: int = 0
    bonus_locked_symbols: int = 0
    bonus_initial_symbols: int = 0
    bonus_respins_played: int = 0
    bonus_respins_left: int = 0
    bonus_new_symbols: int = 0
    bonus_active: bool = False
    bonus_completed: bool = False
    bonus_trigger_symbol: SymbolId | None = None
    bonus_values: tuple["BonusSymbolValue", ...] = ()


class BonusSymbolValue(BaseModel, frozen=True):
    symbol: SymbolId
    tier_name: str
    amount: int
    color: str
    position: tuple[int, int] | None = None
