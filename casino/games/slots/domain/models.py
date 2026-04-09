from __future__ import annotations

from pydantic import BaseModel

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
