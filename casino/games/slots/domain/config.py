from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from casino.games.slots.domain.symbols import SymbolId

GridPosition = tuple[int, int]


class WeightedSymbol(BaseModel, frozen=True):
    symbol: SymbolId
    weight: int
    payouts: tuple[int, int, int]
    display_glyph: str
    fallback_glyph: str

    @field_validator("payouts")
    @classmethod
    def valid_payouts(cls, v: tuple[int, int, int]) -> tuple[int, int, int]:
        if len(v) != 3:
            raise ValueError("payouts must contain exactly 3 values for 3/4/5 of a kind")
        if any(value <= 0 for value in v):
            raise ValueError("all payout values must be positive")
        if not (v[0] < v[1] < v[2]):
            raise ValueError("payouts must be strictly increasing for 3/4/5 of a kind")
        return v

    def payout_for_count(self, count: int) -> int:
        if count < 3 or count > 5:
            raise ValueError("payout count must be in range 3..5")
        return self.payouts[count - 3]


class Payline(BaseModel, frozen=True):
    index: int
    positions: tuple[GridPosition, ...]


class SlotMachineTheme(BaseModel, frozen=True):
    screen_background: str = "#120b07"
    screen_foreground: str = "#eadfca"
    header_background: str = "#22140d"
    header_border: str = "#6c4a1f"
    title_color: str = "#f6ce77"
    title_glow_color: str = "#ff9345"
    wallet_color: str = "#ffd373"
    frame_border: str = "#d6a24f"
    frame_background: str = "#140f0a"
    frame_spinning_border: str = "#ff7f45"
    frame_spinning_background: str = "#2a130a"
    reel_border: str = "#b7823a"
    reel_background: str = "#060b17"
    bet_label_color: str = "#ffd373"
    line_label_color: str = "#d7b484"
    status_color: str = "#f4e6c8"
    win_overlay_border: str = "#ff9345"
    win_overlay_background: str = "#3c130f"
    win_overlay_color: str = "#ffd373"


class SlotMachineConfig(BaseModel, frozen=True):
    name: str
    rows: int
    cols: int
    symbols: tuple[WeightedSymbol, ...]
    paylines: tuple[Payline, ...]
    line_presets: tuple[int, ...]
    bet_presets: tuple[int, ...]
    big_win_threshold: int = 24
    theme: SlotMachineTheme = Field(default_factory=SlotMachineTheme)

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

    @field_validator("line_presets")
    @classmethod
    def valid_line_presets(cls, v: tuple[int, ...]) -> tuple[int, ...]:
        if not v:
            raise ValueError("machine must define at least one line preset")
        if any(preset <= 0 for preset in v):
            raise ValueError("line presets must be positive")
        if tuple(sorted(set(v))) != v:
            raise ValueError("line presets must be strictly increasing and unique")
        return v

    @field_validator("line_presets")
    @classmethod
    def line_presets_fit_paylines(cls, v: tuple[int, ...], info: object) -> tuple[int, ...]:
        data = getattr(info, "data", {})
        paylines: tuple[Payline, ...] | None = data.get("paylines") if isinstance(data, dict) else None
        if paylines and v[-1] > len(paylines):
            raise ValueError("largest line preset cannot exceed number of paylines")
        return v

    @field_validator("bet_presets")
    @classmethod
    def valid_bet_presets(cls, v: tuple[int, ...]) -> tuple[int, ...]:
        if not v:
            raise ValueError("machine must define at least one bet preset")
        if any(preset <= 0 for preset in v):
            raise ValueError("bet presets must be positive")
        if tuple(sorted(set(v))) != v:
            raise ValueError("bet presets must be strictly increasing and unique")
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

    @property
    def min_bet(self) -> int:
        return self.bet_presets[0]

    @property
    def max_bet(self) -> int:
        return self.bet_presets[-1]
