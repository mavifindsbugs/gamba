from __future__ import annotations

from itertools import product

from casino.games.slots.domain.config import (
    HoldAndSpinRule,
    JackpotTier,
    Payline,
    SlotMachineConfig,
    SlotMachineFeatures,
    SlotMachineTheme,
    WeightedSymbol,
    WildRule,
)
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
            weight=6,
            payouts=(1, 4, 12),
            display_glyph="🍀",
            fallback_glyph="V",
        ),
        WeightedSymbol(
            symbol=SymbolId.COIN,
            weight=35,
            payouts=(2, 6, 24),
            display_glyph="💰",
            fallback_glyph="O",
        ),
        WeightedSymbol(
            symbol=SymbolId.RAINBOW,
            weight=29,
            payouts=(4, 10, 36),
            display_glyph="🌈",
            fallback_glyph="R",
        ),
        WeightedSymbol(
            symbol=SymbolId.SHAMROCK,
            weight=17,
            payouts=(6, 18, 72),
            display_glyph="⭐",
            fallback_glyph="S",
        ),
        WeightedSymbol(
            symbol=SymbolId.HAT,
            weight=10,
            payouts=(14, 50, 220),
            display_glyph="🎩",
            fallback_glyph="H",
        ),
        WeightedSymbol(
            symbol=SymbolId.WILD,
            weight=3,
            payouts=(12, 40, 150),
            display_glyph="🃏",
            fallback_glyph="W",
        ),
    ),
    paylines=_build_paylines(rows=4, cols=5),
    line_presets=(1, 5, 10, 25, 50),
    bet_presets=(1, 2, 5, 10, 25, 50, 100),
    big_win_threshold=75,
    theme=SlotMachineTheme(
        screen_background="#06140c",
        screen_foreground="#d8f1dc",
        header_background="#0d2617",
        header_border="#3f8f57",
        title_color="#8ff0a4",
        title_glow_color="#d6ff8a",
        wallet_color="#e6ff9a",
        frame_border="#69c37f",
        frame_background="#0b1f14",
        frame_spinning_border="#e6ff8f",
        frame_spinning_background="#153523",
        reel_border="#4ea66b",
        reel_background="#07180f",
        bet_label_color="#d7ff9b",
        line_label_color="#9fe4ad",
        status_color="#def8df",
        win_overlay_border="#9ae66d",
        win_overlay_background="#113020",
        win_overlay_color="#ebffd2",
    ),
    features=SlotMachineFeatures(
        wild_rules=(
            WildRule(symbol=SymbolId.WILD, does_not_substitute=(SymbolId.CLOVER,)),
        ),
        hold_and_spin_rules=(
            HoldAndSpinRule(
                trigger_symbol=SymbolId.CLOVER,
                trigger_count=5,
                respins=3,
                respin_hit_rate=0.055,
                jackpot_tiers=(
                    JackpotTier(name="mini", total_bet_multiplier=1, weight=167, color="green"),
                    JackpotTier(name="medium", total_bet_multiplier=2, weight=15, color="blue"),
                    JackpotTier(name="large", total_bet_multiplier=10, weight=5, color="red"),
                    JackpotTier(name="jackpot", total_bet_multiplier=150, weight=1, color="purple"),
                ),
            ),
        ),
    ),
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
    theme=SlotMachineTheme(
        screen_background="#120b07",
        screen_foreground="#eadfca",
        header_background="#22140d",
        header_border="#6c4a1f",
        title_color="#f6ce77",
        title_glow_color="#ff9345",
        wallet_color="#ffd373",
        frame_border="#d6a24f",
        frame_background="#140f0a",
        frame_spinning_border="#ff7f45",
        frame_spinning_background="#2a130a",
        reel_border="#b7823a",
        reel_background="#060b17",
        bet_label_color="#ffd373",
        line_label_color="#d7b484",
        status_color="#f4e6c8",
        win_overlay_border="#ff9345",
        win_overlay_background="#3c130f",
        win_overlay_color="#ffd373",
    ),
)
