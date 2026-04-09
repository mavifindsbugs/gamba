from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Iterable


ROWS = 4
COLS = 5


# NerdFont-focused defaults with readable fallbacks.
SYMBOLS = {
    "bell": "🔔",
    "cherry": "🍒",
    "lemon": "🍋",
    "gem": "💎",
    "crown": "👑",
}

FALLBACK_SYMBOLS = {
    "bell": "B",
    "cherry": "C",
    "lemon": "L",
    "gem": "G",
    "crown": "K",
}

WEIGHTS: dict[str, int] = {
    "bell": 34,
    "cherry": 28,
    "lemon": 22,
    "gem": 11,
    "crown": 5,
}

PAYOUTS: dict[str, int] = {
    "bell": 2,
    "cherry": 3,
    "lemon": 4,
    "gem": 8,
    "crown": 16,
}

PAYLINES: tuple[tuple[tuple[int, int], ...], ...] = (
    # Horizontal lines (4)
    ((0, 0), (0, 1), (0, 2), (0, 3), (0, 4)),
    ((1, 0), (1, 1), (1, 2), (1, 3), (1, 4)),
    ((2, 0), (2, 1), (2, 2), (2, 3), (2, 4)),
    ((3, 0), (3, 1), (3, 2), (3, 3), (3, 4)),
    # Diagonal/zig-zag style lines (6)
    ((0, 0), (1, 1), (2, 2), (1, 3), (0, 4)),
    ((3, 0), (2, 1), (1, 2), (2, 3), (3, 4)),
    ((1, 0), (0, 1), (1, 2), (2, 3), (1, 4)),
    ((2, 0), (3, 1), (2, 2), (1, 3), (2, 4)),
    ((3, 0), (2, 1), (1, 2), (0, 3), (1, 4)),
    ((0, 0), (1, 1), (2, 2), (3, 3), (2, 4)),
)


@dataclass(frozen=True)
class WinLine:
    symbol: str
    line_index: int
    multiplier: int


@dataclass(frozen=True)
class SpinResult:
    grid: tuple[tuple[str, ...], ...]
    wins: tuple[WinLine, ...]
    total_multiplier: int


class SlotEngine:
    def __init__(self, *, seed: int | None = None) -> None:
        self.random = Random(seed)
        self.symbol_keys: tuple[str, ...] = tuple(WEIGHTS.keys())
        self.weight_values: tuple[int, ...] = tuple(WEIGHTS.values())

    def pick_symbol(self) -> str:
        return self.random.choices(self.symbol_keys, weights=self.weight_values, k=1)[0]

    def roll_grid(self) -> tuple[tuple[str, ...], ...]:
        return tuple(tuple(self.pick_symbol() for _ in range(COLS)) for _ in range(ROWS))

    def evaluate_lines(self, grid: tuple[tuple[str, ...], ...]) -> tuple[WinLine, ...]:
        wins: list[WinLine] = []
        for idx, line in enumerate(PAYLINES):
            values = [grid[r][c] for r, c in line]
            if all(v == values[0] for v in values[1:]):
                symbol = values[0]
                wins.append(WinLine(symbol=symbol, line_index=idx, multiplier=PAYOUTS[symbol]))
        return tuple(wins)

    def spin(self) -> SpinResult:
        grid = self.roll_grid()
        wins = self.evaluate_lines(grid)
        total_multiplier = sum(w.multiplier for w in wins)
        return SpinResult(grid=grid, wins=wins, total_multiplier=total_multiplier)


def map_symbols(grid: Iterable[Iterable[str]], use_fallback: bool = False) -> tuple[tuple[str, ...], ...]:
    icon_map = FALLBACK_SYMBOLS if use_fallback else SYMBOLS
    rows = [[icon_map[s] for s in row] for row in grid]
    return tuple(tuple(row) for row in rows)
