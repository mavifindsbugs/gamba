import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from casino.core.wallet import Wallet
from casino.games.slots.application.session import SlotSession
from casino.games.slots.domain.engine import SlotEngine
from casino.games.slots.domain.machines import NEON_CLASSIC
from casino.games.slots.domain.models import Grid
from casino.games.slots.domain.symbols import SymbolId


def make_engine(seed: int = 0) -> SlotEngine:
    return SlotEngine(NEON_CLASSIC, seed=seed)


def make_uniform_grid(symbol: SymbolId) -> Grid:
    rows = NEON_CLASSIC.rows
    cols = NEON_CLASSIC.cols
    return tuple(tuple(symbol for _ in range(cols)) for _ in range(rows))


class TestSlotEngine:
    def test_all_paylines_hit_on_uniform_grid(self) -> None:
        engine = make_engine()
        grid = make_uniform_grid(SymbolId.CROWN)
        wins = engine._evaluate_paylines(grid)
        assert len(wins) == len(NEON_CLASSIC.paylines)

    def test_diagonal_win_on_diagonal_grid(self) -> None:
        engine = make_engine()
        grid = (
            (SymbolId.GEM, SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM),
            (SymbolId.BELL, SymbolId.GEM, SymbolId.LEMON, SymbolId.GEM, SymbolId.BELL),
            (SymbolId.CHERRY, SymbolId.BELL, SymbolId.GEM, SymbolId.LEMON, SymbolId.CHERRY),
            (SymbolId.LEMON, SymbolId.CHERRY, SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON),
        )
        wins = engine._evaluate_paylines(grid)
        assert len(wins) == 1
        assert wins[0].symbol == SymbolId.GEM
        assert wins[0].multiplier == NEON_CLASSIC.symbol_by_id(SymbolId.GEM).payout_multiplier

    def test_spin_result_multiplier_non_negative(self) -> None:
        result = make_engine(seed=33).spin()
        assert result.total_multiplier >= 0

    def test_spin_grid_dimensions(self) -> None:
        result = make_engine().spin()
        assert len(result.grid) == NEON_CLASSIC.rows
        assert all(len(row) == NEON_CLASSIC.cols for row in result.grid)

    def test_spin_grid_contains_valid_symbols(self) -> None:
        result = make_engine().spin()
        valid = set(NEON_CLASSIC.symbol_ids)
        for row in result.grid:
            for symbol in row:
                assert symbol in valid

    @given(seed=st.integers(min_value=0, max_value=10_000))
    @settings(max_examples=200)
    def test_total_multiplier_equals_sum_of_win_multipliers(self, seed: int) -> None:
        result = make_engine(seed=seed).spin()
        assert result.total_multiplier == sum(w.multiplier for w in result.wins)


class TestWallet:
    def test_debit_reduces_balance(self) -> None:
        wallet = Wallet(balance=1000)
        assert wallet.debit(200).balance == 800

    def test_debit_floors_at_zero(self) -> None:
        wallet = Wallet(balance=50)
        assert wallet.debit(999).balance == 0

    def test_credit_increases_balance(self) -> None:
        wallet = Wallet(balance=100)
        assert wallet.credit(50).balance == 150

    def test_can_afford_true(self) -> None:
        assert Wallet(balance=100).can_afford(100)

    def test_can_afford_false(self) -> None:
        assert not Wallet(balance=99).can_afford(100)

    def test_wallet_immutable(self) -> None:
        w = Wallet(balance=500)
        w.debit(100)
        assert w.balance == 500


class TestSlotSession:
    def _session(self, balance: int = 1000, bet: int = 50) -> SlotSession:
        return SlotSession(
            engine=SlotEngine(NEON_CLASSIC, seed=1),
            wallet=Wallet(balance=balance),
            bet=bet,
        )

    def test_spin_debits_bet(self) -> None:
        session = self._session(balance=1000, bet=50)
        initial = session.wallet.balance
        outcome = session.spin()
        if outcome.payout == 0:
            assert outcome.wallet_after.balance == initial - 50
        else:
            assert outcome.wallet_after.balance == initial - 50 + outcome.payout

    def test_spin_raises_when_insufficient(self) -> None:
        session = self._session(balance=10, bet=50)
        with pytest.raises(ValueError):
            session.spin()

    def test_adjust_bet_clamps_to_config(self) -> None:
        session = self._session(bet=NEON_CLASSIC.min_bet)
        session.adjust_bet(-9999)
        assert session.bet == NEON_CLASSIC.min_bet
        session.adjust_bet(9999)
        assert session.bet == NEON_CLASSIC.max_bet

    @given(seed=st.integers(0, 5000))
    @settings(max_examples=100)
    def test_wallet_never_negative_after_spin(self, seed: int) -> None:
        session = SlotSession(
            engine=SlotEngine(NEON_CLASSIC, seed=seed),
            wallet=Wallet(balance=500),
            bet=50,
        )
        for _ in range(5):
            if session.can_spin():
                outcome = session.spin()
                assert outcome.wallet_after.balance >= 0
