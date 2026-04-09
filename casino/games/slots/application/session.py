from __future__ import annotations

from dataclasses import dataclass

from casino.core.wallet import Wallet
from casino.games.slots.domain.config import HoldAndSpinRule
from casino.games.slots.domain.engine import SlotEngine
from casino.games.slots.domain.models import BonusSymbolValue, SpinResult


@dataclass
class SpinOutcome:
    result: SpinResult
    bet: int
    spin_cost: int
    payout: int
    used_free_spin: bool
    free_spins_awarded: int
    free_spins_remaining: int
    wallet_after: Wallet


@dataclass
class _BonusRoundState:
    rule: HoldAndSpinRule
    locked_values: tuple[BonusSymbolValue, ...]
    initial_symbols: int
    respins_left: int
    respins_played: int


class SlotSession:
    def __init__(self, engine: SlotEngine, wallet: Wallet, bet: int) -> None:
        self._engine = engine
        self._wallet = wallet
        self._bet = 0
        self._bet_presets = engine._config.bet_presets
        self._line_presets = engine._config.line_presets
        self._active_lines = self._line_presets[0]
        self._free_spins_remaining = 0
        self._free_spin_feature_state: dict[str, str | int | bool] | None = None
        self._bonus_round: _BonusRoundState | None = None
        self._force_next_free_spin_trigger = False
        self.set_bet(bet)

    @property
    def wallet(self) -> Wallet:
        return self._wallet

    @property
    def bet(self) -> int:
        return self._bet

    @property
    def active_lines(self) -> int:
        return self._active_lines

    @property
    def bet_presets(self) -> tuple[int, ...]:
        return self._bet_presets

    @property
    def line_presets(self) -> tuple[int, ...]:
        return self._line_presets

    @property
    def total_bet(self) -> int:
        return self._bet * self._active_lines

    @property
    def free_spins_remaining(self) -> int:
        return self._free_spins_remaining

    @property
    def in_free_spins(self) -> bool:
        return self._free_spins_remaining > 0

    @property
    def in_bonus_round(self) -> bool:
        return self._bonus_round is not None

    @property
    def wager_locked(self) -> bool:
        return self.in_free_spins or self.in_bonus_round

    @property
    def spin_cost(self) -> int:
        return 0 if self.wager_locked else self.total_bet

    def set_bet(self, amount: int) -> None:
        if self.wager_locked:
            return
        min_bet = self._bet_presets[0]
        max_bet = self._bet_presets[-1]
        clamped = max(min_bet, min(max_bet, amount))
        self._bet = min(self._bet_presets, key=lambda preset: (abs(preset - clamped), preset))

    def adjust_bet(self, delta: int) -> None:
        self.set_bet(self._bet + delta)

    def adjust_bet_preset(self, step: int) -> None:
        if self.wager_locked:
            return
        current_index = self._bet_presets.index(self._bet)
        new_index = max(0, min(len(self._bet_presets) - 1, current_index + step))
        self._bet = self._bet_presets[new_index]

    def set_active_lines(self, amount: int) -> None:
        if self.wager_locked:
            return
        min_lines = self._line_presets[0]
        max_lines = self._line_presets[-1]
        clamped = max(min_lines, min(max_lines, amount))
        self._active_lines = min(self._line_presets, key=lambda preset: (abs(preset - clamped), preset))

    def adjust_active_lines(self, delta: int) -> None:
        if self.wager_locked:
            return
        current_index = self._line_presets.index(self._active_lines)
        new_index = max(0, min(len(self._line_presets) - 1, current_index + delta))
        self._active_lines = self._line_presets[new_index]

    def can_spin(self) -> bool:
        return self.wager_locked or self._wallet.can_afford(self.total_bet)

    def arm_guaranteed_next_free_spin(self) -> None:
        if not self._has_trigger_features():
            return
        self._force_next_free_spin_trigger = True

    def spin(self) -> SpinOutcome:
        if not self.can_spin():
            raise ValueError("insufficient balance")

        using_bonus_round = self._bonus_round is not None
        using_free_spin = not using_bonus_round and self._free_spins_remaining > 0
        spin_cost = 0 if (using_bonus_round or using_free_spin) else self.total_bet

        if using_bonus_round:
            result = self._spin_bonus_round()
        elif using_free_spin:
            self._free_spins_remaining -= 1
            result = self._spin_result_with_guarantee_if_needed(
                free_spin_feature_state=self._free_spin_feature_state,
            )
        else:
            self._wallet = self._wallet.debit(self.total_bet)
            result = self._spin_result_with_guarantee_if_needed()

        self._sync_bonus_round_state(result)
        self._sync_free_spin_feature_state(result, using_free_spin=using_free_spin)
        self._free_spins_remaining += result.free_spins_awarded
        cap = self._free_spin_cap()
        if cap is not None:
            self._free_spins_remaining = min(self._free_spins_remaining, cap)
        if self._free_spins_remaining <= 0:
            self._free_spin_feature_state = None
        line_payout = self._bet * result.total_multiplier
        payout = line_payout + result.bonus_payout

        if payout > 0:
            self._wallet = self._wallet.credit(payout)

        return SpinOutcome(
            result=result,
            bet=self._bet,
            spin_cost=spin_cost,
            payout=payout,
            used_free_spin=using_free_spin,
            free_spins_awarded=result.free_spins_awarded,
            free_spins_remaining=self._free_spins_remaining,
            wallet_after=self._wallet,
        )

    def sync_wallet(self, balance: int) -> None:
        self._wallet = Wallet(balance=balance)

    def _spin_result_with_guarantee_if_needed(
        self,
        *,
        free_spin_feature_state: dict[str, str | int | bool] | None = None,
    ) -> SpinResult:
        result = self._engine.spin(
            active_line_count=self._active_lines,
            total_bet=self.total_bet,
            free_spin_feature_state=free_spin_feature_state,
        )
        if not self._force_next_free_spin_trigger:
            return result

        if not self._has_trigger_features():
            self._force_next_free_spin_trigger = False
            return result

        self._force_next_free_spin_trigger = False
        if result.free_spins_awarded > 0 or result.bonus_triggered:
            return result

        for _ in range(400):
            reroll = self._engine.spin(
                active_line_count=self._active_lines,
                total_bet=self.total_bet,
                free_spin_feature_state=free_spin_feature_state,
            )
            if reroll.free_spins_awarded > 0 or reroll.bonus_triggered:
                return reroll
        return result

    def _spin_bonus_round(self) -> SpinResult:
        assert self._bonus_round is not None
        return self._engine.respin_hold_and_spin(
            rule=self._bonus_round.rule,
            locked_values=self._bonus_round.locked_values,
            initial_symbols=self._bonus_round.initial_symbols,
            respins_left=self._bonus_round.respins_left,
            respins_played=self._bonus_round.respins_played,
            total_bet=self.total_bet,
        )

    def _sync_bonus_round_state(self, result: SpinResult) -> None:
        if self._bonus_round is not None:
            if result.bonus_active:
                self._bonus_round = _BonusRoundState(
                    rule=self._bonus_round.rule,
                    locked_values=result.bonus_values,
                    initial_symbols=self._bonus_round.initial_symbols,
                    respins_left=result.bonus_respins_left,
                    respins_played=result.bonus_respins_played,
                )
            else:
                self._bonus_round = None
            return

        if not result.bonus_active or result.bonus_trigger_symbol is None:
            return

        rule = self._engine.hold_and_spin_rule_for_symbol(result.bonus_trigger_symbol)
        if rule is None:
            return

        self._bonus_round = _BonusRoundState(
            rule=rule,
            locked_values=result.bonus_values,
            initial_symbols=result.bonus_initial_symbols,
            respins_left=result.bonus_respins_left,
            respins_played=result.bonus_respins_played,
        )

    def _sync_free_spin_feature_state(self, result: SpinResult, *, using_free_spin: bool) -> None:
        if using_free_spin:
            return

        triggered = self._triggered_free_spin_feature_state(result)
        if triggered is not None:
            self._free_spin_feature_state = triggered

    @staticmethod
    def _triggered_free_spin_feature_state(result: SpinResult) -> dict[str, str | int | bool] | None:
        for key, state in result.feature_states.items():
            if not key.startswith("free_spins:"):
                continue
            if state.get("free_spins_awarded", 0) <= 0:
                continue
            snapshot = dict(state)
            snapshot["feature_key"] = key
            return snapshot
        return None

    def _free_spin_cap(self) -> int | None:
        if self._free_spin_feature_state is None:
            return None
        cap = self._free_spin_feature_state.get("max_total_spins")
        if isinstance(cap, int) and cap > 0:
            return cap
        return None

    def _has_trigger_features(self) -> bool:
        features = self._engine._config.features
        return bool(features.free_spin_rules or features.hold_and_spin_rules)
