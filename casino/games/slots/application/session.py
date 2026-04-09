from __future__ import annotations

from dataclasses import dataclass

from casino.core.wallet import Wallet
from casino.games.slots.domain.engine import SlotEngine
from casino.games.slots.domain.models import SpinResult


@dataclass
class SpinOutcome:
    result: SpinResult
    bet: int
    payout: int
    wallet_after: Wallet


class SlotSession:
    def __init__(self, engine: SlotEngine, wallet: Wallet, bet: int) -> None:
        self._engine = engine
        self._wallet = wallet
        self._bet = 0
        self._bet_presets = engine._config.bet_presets
        self._line_presets = engine._config.line_presets
        self._active_lines = self._line_presets[0]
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

    def set_bet(self, amount: int) -> None:
        min_bet = self._bet_presets[0]
        max_bet = self._bet_presets[-1]
        clamped = max(min_bet, min(max_bet, amount))
        self._bet = min(self._bet_presets, key=lambda preset: (abs(preset - clamped), preset))

    def adjust_bet(self, delta: int) -> None:
        self.set_bet(self._bet + delta)

    def adjust_bet_preset(self, step: int) -> None:
        current_index = self._bet_presets.index(self._bet)
        new_index = max(0, min(len(self._bet_presets) - 1, current_index + step))
        self._bet = self._bet_presets[new_index]

    def set_active_lines(self, amount: int) -> None:
        min_lines = self._line_presets[0]
        max_lines = self._line_presets[-1]
        clamped = max(min_lines, min(max_lines, amount))
        self._active_lines = min(self._line_presets, key=lambda preset: (abs(preset - clamped), preset))

    def adjust_active_lines(self, delta: int) -> None:
        current_index = self._line_presets.index(self._active_lines)
        new_index = max(0, min(len(self._line_presets) - 1, current_index + delta))
        self._active_lines = self._line_presets[new_index]

    def can_spin(self) -> bool:
        return self._wallet.can_afford(self.total_bet)

    def spin(self) -> SpinOutcome:
        if not self.can_spin():
            raise ValueError("insufficient balance")

        self._wallet = self._wallet.debit(self.total_bet)
        result = self._engine.spin(active_line_count=self._active_lines)
        payout = self._bet * result.total_multiplier

        if payout > 0:
            self._wallet = self._wallet.credit(payout)

        return SpinOutcome(
            result=result,
            bet=self._bet,
            payout=payout,
            wallet_after=self._wallet,
        )

    def sync_wallet(self, balance: int) -> None:
        self._wallet = Wallet(balance=balance)
