from __future__ import annotations

from itertools import product

from casino.games.slots.domain.config import Payline, SlotMachineConfig, WeightedSymbol
from casino.games.slots.domain.symbols import SymbolId


_BASE_ROW_PATHS: tuple[tuple[int, ...], ...] = (
    (0, 0, 0, 0, 0),
    (1, 1, 1, 1, 1),
    (2, 2, 2, 2, 2),
    (3, 3, 3, 3, 3),
    (0, 1, 2, 1, 0),
    (3, 2, 1, 2, 3),
    (1, 0, 1, 2, 1),
    (2, 3, 2, 1, 2),
    (3, 2, 1, 0, 1),
    (0, 1, 2, 3, 2),
    (0, 0, 1, 0, 0),
    (3, 3, 2, 3, 3),
    (1, 1, 0, 1, 1),
    (2, 2, 3, 2, 2),
    (0, 1, 1, 1, 0),
    (3, 2, 2, 2, 3),
    (1, 2, 2, 2, 1),
    (2, 1, 1, 1, 2),
    (0, 1, 0, 1, 0),
    (3, 2, 3, 2, 3),
    (1, 2, 1, 2, 1),
    (2, 1, 2, 1, 2),
    (0, 0, 0, 1, 2),
    (3, 3, 3, 2, 1),
    (1, 0, 0, 0, 1),
)


def _build_paylines(rows: int, cols: int) -> tuple[Payline, ...]:
    known = set(_BASE_ROW_PATHS)
    candidates = [
        path
        for path in product(range(rows), repeat=cols)
        if all(abs(path[i] - path[i - 1]) <= 1 for i in range(1, cols))
    ]
    candidates.sort(key=lambda path: (sum(abs(path[i] - path[i - 1]) for i in range(1, cols)), path))

    all_paths = list(_BASE_ROW_PATHS)
    for path in candidates:
        if path in known:
            continue
        all_paths.append(path)
        known.add(path)
        if len(all_paths) == 50:
            break

    return tuple(
        Payline(index=index, positions=tuple((row, col) for col, row in enumerate(path)))
        for index, path in enumerate(all_paths)
    )

SHAMROCK_SPINS = SlotMachineConfig(
    name="Clover Sink",
    rows=4,
    cols=5,
    symbols=(
        WeightedSymbol(
            symbol=SymbolId.CLOVER,
            weight=38,
            payouts=(3, 10, 45),
            display_glyph="🍀",
            fallback_glyph="V",
        ),
        WeightedSymbol(
            symbol=SymbolId.COIN,
            weight=27,
            payouts=(5, 18, 80),
            display_glyph="💰",
            fallback_glyph="O",
        ),
        WeightedSymbol(
            symbol=SymbolId.RAINBOW,
            weight=20,
            payouts=(8, 30, 120),
            display_glyph="🌈",
            fallback_glyph="R",
        ),
        WeightedSymbol(
            symbol=SymbolId.SHAMROCK,
            weight=10,
            payouts=(15, 70, 280),
            display_glyph="⭐",
            fallback_glyph="S",
        ),
        WeightedSymbol(
            symbol=SymbolId.HAT,
            weight=5,
            payouts=(35, 200, 800),
            display_glyph="🎩",
            fallback_glyph="H",
        ),
    ),
    paylines=_build_paylines(rows=4, cols=5),
    line_presets=(1, 5, 10, 25, 50),
    bet_presets=(1, 2, 5, 10, 25, 50, 100),
    big_win_threshold=75,
)

NEON_CLASSIC = SlotMachineConfig(
    name="Book of Bra",
    rows=4,
    cols=5,
    symbols=(
        WeightedSymbol(
            symbol=SymbolId.BELL,
            weight=34,
            payouts=(3, 10, 50),
            display_glyph="🔔",
            fallback_glyph="B",
        ),
        WeightedSymbol(
            symbol=SymbolId.CHERRY,
            weight=28,
            payouts=(5, 20, 90),
            display_glyph="🍒",
            fallback_glyph="C",
        ),
        WeightedSymbol(
            symbol=SymbolId.LEMON,
            weight=22,
            payouts=(8, 32, 130),
            display_glyph="🍋",
            fallback_glyph="L",
        ),
        WeightedSymbol(
            symbol=SymbolId.GEM,
            weight=11,
            payouts=(16, 80, 320),
            display_glyph="💎",
            fallback_glyph="G",
        ),
        WeightedSymbol(
            symbol=SymbolId.CROWN,
            weight=5,
            payouts=(40, 240, 1000),
            display_glyph="👑",
            fallback_glyph="K",
        ),
    ),
    paylines=_build_paylines(rows=4, cols=5),
    line_presets=(1, 5, 10, 20, 25, 50),
    bet_presets=(1, 2, 5, 10, 20, 25, 50, 100),
    big_win_threshold=100,
)
