from __future__ import annotations

from dataclasses import dataclass

from gamba.core.wallet import Wallet
from gamba.games.cards.domain.engine import BoosterEngine
from gamba.games.cards.domain.models import OpenResult


@dataclass
class BoosterOutcome:
    result: OpenResult
    pack_size: int
    pack_cost: int
    payout: int
    wallet_after: Wallet


class BoosterSession:
    def __init__(
        self,
        engine: BoosterEngine,
        wallet: Wallet,
        pack_size: int | None = None,
    ) -> None:
        self._engine = engine
        self._wallet = wallet
        self._pack_size = engine.config.default_pack_size
        self.set_pack_size(pack_size or engine.config.default_pack_size)

    @property
    def wallet(self) -> Wallet:
        return self._wallet

    @property
    def pack_size(self) -> int:
        return self._pack_size

    @property
    def pack_size_presets(self) -> tuple[int, ...]:
        return self._engine.config.pack_size_presets

    @property
    def pack_cost(self) -> int:
        return self._engine.config.pack_cost_for_size(self._pack_size)

    def set_pack_size(self, pack_size: int) -> None:
        self._pack_size = self._engine.config.validate_pack_size(pack_size)

    def adjust_pack_size(self, step: int) -> None:
        current_index = self.pack_size_presets.index(self._pack_size)
        new_index = max(0, min(len(self.pack_size_presets) - 1, current_index + step))
        self._pack_size = self.pack_size_presets[new_index]

    def can_open(self) -> bool:
        return True

    def open_pack(self) -> BoosterOutcome:
        charged_cost = self.pack_cost if self._wallet.can_afford(self.pack_cost) else 0
        self._wallet = self._wallet.debit(charged_cost)
        result = self._engine.open_pack(self._pack_size)
        self._wallet = self._wallet.credit(result.total_credits)
        return BoosterOutcome(
            result=result,
            pack_size=self._pack_size,
            pack_cost=charged_cost,
            payout=result.total_credits,
            wallet_after=self._wallet,
        )

    def sync_wallet(self, balance: int) -> None:
        self._wallet = Wallet(balance=balance)