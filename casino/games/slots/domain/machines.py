from __future__ import annotations

from casino.games.slots.domain.config import Payline, SlotMachineConfig, WeightedSymbol
from casino.games.slots.domain.symbols import SymbolId

NEON_CLASSIC = SlotMachineConfig(
    name="4x5 Neon Slots",
    rows=4,
    cols=5,
    symbols=(
        WeightedSymbol(
            symbol=SymbolId.BELL,
            weight=34,
            payout_multiplier=2,
            display_glyph="🔔",
            fallback_glyph="B",
        ),
        WeightedSymbol(
            symbol=SymbolId.CHERRY,
            weight=28,
            payout_multiplier=3,
            display_glyph="🍒",
            fallback_glyph="C",
        ),
        WeightedSymbol(
            symbol=SymbolId.LEMON,
            weight=22,
            payout_multiplier=4,
            display_glyph="🍋",
            fallback_glyph="L",
        ),
        WeightedSymbol(
            symbol=SymbolId.GEM,
            weight=11,
            payout_multiplier=8,
            display_glyph="💎",
            fallback_glyph="G",
        ),
        WeightedSymbol(
            symbol=SymbolId.CROWN,
            weight=5,
            payout_multiplier=16,
            display_glyph="👑",
            fallback_glyph="K",
        ),
    ),
    paylines=(
        Payline(index=0, positions=((0, 0), (0, 1), (0, 2), (0, 3), (0, 4))),
        Payline(index=1, positions=((1, 0), (1, 1), (1, 2), (1, 3), (1, 4))),
        Payline(index=2, positions=((2, 0), (2, 1), (2, 2), (2, 3), (2, 4))),
        Payline(index=3, positions=((3, 0), (3, 1), (3, 2), (3, 3), (3, 4))),
        Payline(index=4, positions=((0, 0), (1, 1), (2, 2), (1, 3), (0, 4))),
        Payline(index=5, positions=((3, 0), (2, 1), (1, 2), (2, 3), (3, 4))),
        Payline(index=6, positions=((1, 0), (0, 1), (1, 2), (2, 3), (1, 4))),
        Payline(index=7, positions=((2, 0), (3, 1), (2, 2), (1, 3), (2, 4))),
        Payline(index=8, positions=((3, 0), (2, 1), (1, 2), (0, 3), (1, 4))),
        Payline(index=9, positions=((0, 0), (1, 1), (2, 2), (3, 3), (2, 4))),
    ),
)
