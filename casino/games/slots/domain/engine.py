from __future__ import annotations

from random import Random

from casino.games.slots.domain.config import SlotMachineConfig
from casino.games.slots.domain.models import Grid, SpinResult, WinLine
from casino.games.slots.domain.symbols import SymbolId


class SlotEngine:
    def __init__(self, config: SlotMachineConfig, *, seed: int | None = None) -> None:
        self._config = config
        self._random = Random(seed)

    def spin(self) -> SpinResult:
        grid = self._roll_grid()
        wins = self._evaluate_paylines(grid)
        total_multiplier = sum(w.multiplier for w in wins)
        return SpinResult(grid=grid, wins=wins, total_multiplier=total_multiplier)

    def _roll_grid(self) -> Grid:
        return tuple(
            tuple(self._pick_symbol() for _ in range(self._config.cols))
            for _ in range(self._config.rows)
        )

    def _pick_symbol(self) -> SymbolId:
        return self._random.choices(
            self._config.symbol_ids,
            weights=self._config.weights,
            k=1,
        )[0]

    def _evaluate_paylines(self, grid: Grid) -> tuple[WinLine, ...]:
        wins: list[WinLine] = []
        for payline in self._config.paylines:
            symbols_on_line = [grid[row][col] for row, col in payline.positions]
            first = symbols_on_line[0]
            if all(s == first for s in symbols_on_line[1:]):
                multiplier = self._config.symbol_by_id(first).payout_multiplier
                wins.append(
                    WinLine(symbol=first, payline_index=payline.index, multiplier=multiplier)
                )
        return tuple(wins)
