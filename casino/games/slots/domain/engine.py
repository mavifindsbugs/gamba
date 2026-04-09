from __future__ import annotations

from random import Random

from casino.games.slots.domain.config import SlotMachineConfig
from casino.games.slots.domain.models import Grid, SpinResult, WinLine
from casino.games.slots.domain.symbols import SymbolId


class SlotEngine:
    def __init__(self, config: SlotMachineConfig, *, seed: int | None = None) -> None:
        self._config = config
        self._random = Random(seed)

    def spin(self, active_line_count: int | None = None) -> SpinResult:
        grid = self._roll_grid()
        wins = self._evaluate_paylines(grid, active_line_count)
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

    def _evaluate_paylines(
        self,
        grid: Grid,
        active_line_count: int | None = None,
    ) -> tuple[WinLine, ...]:
        wins: list[WinLine] = []
        paylines = tuple(sorted(self._config.paylines, key=lambda p: p.index))
        if active_line_count is not None:
            active_line_count = max(1, min(active_line_count, len(paylines)))
            paylines = paylines[:active_line_count]

        for payline in paylines:
            symbols_on_line = [grid[row][col] for row, col in payline.positions]
            first = symbols_on_line[0]
            match_count = 1
            for symbol in symbols_on_line[1:]:
                if symbol != first:
                    break
                match_count += 1

            if match_count >= 3:
                multiplier = self._config.symbol_by_id(first).payout_for_count(match_count)
                wins.append(
                    WinLine(
                        symbol=first,
                        payline_index=payline.index,
                        match_count=match_count,
                        multiplier=multiplier,
                    )
                )
        return tuple(wins)
