from __future__ import annotations

from typing import Literal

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


class WildRule(BaseModel, frozen=True):
    symbol: SymbolId
    does_not_substitute: tuple[SymbolId, ...] = ()


class FreeSpinRoundEffect(BaseModel, frozen=True):
    id: str
    kind: Literal["expanding_symbol"]
    eligible_symbols: tuple[SymbolId, ...] = ()
    excluded_symbols: tuple[SymbolId, ...] = ()

    @field_validator("id")
    @classmethod
    def non_empty_id(cls, v: str) -> str:
        value = v.strip()
        if not value:
            raise ValueError("free-spin effect id must not be empty")
        return value


class FreeSpinRule(BaseModel, frozen=True):
    trigger_symbol: SymbolId
    awards: tuple[tuple[int, int], ...]
    anywhere: bool = True
    count_distinct_reels: bool = False
    trigger_symbol_expands_reel: bool = False
    round_effects: tuple[FreeSpinRoundEffect, ...] = ()
    max_total_spins: int | None = None

    @field_validator("awards")
    @classmethod
    def valid_awards(cls, v: tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
        if not v:
            raise ValueError("free-spin awards must define at least one threshold")

        sorted_awards = tuple(sorted(v, key=lambda item: item[0]))
        if sorted_awards != v:
            raise ValueError("free-spin awards must be sorted by trigger count")

        previous_count = 0
        for trigger_count, spins in v:
            if trigger_count <= previous_count:
                raise ValueError("free-spin trigger counts must be strictly increasing")
            if trigger_count <= 0 or spins <= 0:
                raise ValueError("free-spin trigger counts and awards must be positive")
            previous_count = trigger_count
        return v

    def awarded_for_count(self, count: int) -> int:
        awarded = 0
        for trigger_count, spins in self.awards:
            if count < trigger_count:
                break
            awarded = spins
        return awarded

    @field_validator("max_total_spins")
    @classmethod
    def valid_max_total_spins(cls, v: int | None) -> int | None:
        if v is not None and v <= 0:
            raise ValueError("free-spin max_total_spins must be positive when set")
        return v


class SlotMachineFeatures(BaseModel, frozen=True):
    wild_rules: tuple[WildRule, ...] = ()
    free_spin_rules: tuple[FreeSpinRule, ...] = ()
    hold_and_spin_rules: tuple["HoldAndSpinRule", ...] = ()


class JackpotTier(BaseModel, frozen=True):
    name: str
    amount: int | None = None
    total_bet_multiplier: int | None = None
    weight: int = 1
    color: str = "#ffffff"

    @field_validator("weight")
    @classmethod
    def positive_weight(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("jackpot tier weight must be positive")
        return v

    @field_validator("amount", "total_bet_multiplier")
    @classmethod
    def positive_optional_values(cls, v: int | None) -> int | None:
        if v is not None and v <= 0:
            raise ValueError("jackpot tier amount and multiplier must be positive")
        return v

    def model_post_init(self, __context: object) -> None:
        if self.amount is None and self.total_bet_multiplier is None:
            raise ValueError("jackpot tier must define either a fixed amount or a total-bet multiplier")
        if self.amount is not None and self.total_bet_multiplier is not None:
            raise ValueError("jackpot tier cannot define both a fixed amount and a total-bet multiplier")

    def resolve_amount(self, *, total_bet: int) -> int:
        if self.amount is not None:
            return self.amount
        assert self.total_bet_multiplier is not None
        if total_bet <= 0:
            raise ValueError("total bet must be positive when resolving a multiplier jackpot tier")
        return total_bet * self.total_bet_multiplier


class HoldAndSpinRule(BaseModel, frozen=True):
    trigger_symbol: SymbolId
    trigger_count: int = 5
    respins: int = 3
    respin_hit_rate: float = 0.1
    jackpot_tiers: tuple[JackpotTier, ...]

    @field_validator("trigger_count", "respins")
    @classmethod
    def positive_counts(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("trigger count and respins must be positive")
        return v

    @field_validator("respin_hit_rate")
    @classmethod
    def valid_respin_hit_rate(cls, v: float) -> float:
        if not 0 <= v <= 1:
            raise ValueError("respin hit rate must be between 0 and 1")
        return v

    @field_validator("jackpot_tiers")
    @classmethod
    def has_tiers(cls, v: tuple[JackpotTier, ...]) -> tuple[JackpotTier, ...]:
        if not v:
            raise ValueError("hold-and-spin rule must define at least one jackpot tier")
        return v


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
    features: SlotMachineFeatures = Field(default_factory=SlotMachineFeatures)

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
