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
        self._bet = bet

    @property
    def wallet(self) -> Wallet:
        return self._wallet

    @property
    def bet(self) -> int:
        return self._bet

    def set_bet(self, amount: int) -> None:
        config = self._engine._config
        self._bet = max(config.min_bet, min(config.max_bet, amount))

    def adjust_bet(self, delta: int) -> None:
        self.set_bet(self._bet + delta)

    def can_spin(self) -> bool:
        return self._wallet.can_afford(self._bet)

    def spin(self) -> SpinOutcome:
        if not self.can_spin():
            raise ValueError("insufficient balance")

        self._wallet = self._wallet.debit(self._bet)
        result = self._engine.spin()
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
