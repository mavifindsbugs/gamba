import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from math import comb

from casino.core.wallet import Wallet
from casino.games.slots.application.session import SlotSession
from casino.games.slots.domain.engine import SlotEngine
from casino.games.slots.domain.machines import NEON_CLASSIC, SHAMROCK_SPINS
from casino.games.slots.domain.models import Grid, SpinResult
from casino.games.slots.domain.symbols import SymbolId
from casino.games.slots.ui.reel_widget import ReelWidget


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
        gem_five = [
            win for win in wins
            if win.symbol == SymbolId.GEM and win.match_count == 5
        ]
        assert gem_five
        assert gem_five[0].multiplier == NEON_CLASSIC.symbol_by_id(SymbolId.GEM).payout_for_count(5)

    def test_three_of_kind_pays_on_active_line(self) -> None:
        engine = make_engine()
        grid = (
            (SymbolId.BELL, SymbolId.BELL, SymbolId.BELL, SymbolId.GEM, SymbolId.CROWN),
            (SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL),
            (SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.CHERRY),
            (SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON),
        )
        wins = engine._evaluate_paylines(grid, active_line_count=1)
        assert len(wins) == 1
        assert wins[0].symbol == SymbolId.BELL
        assert wins[0].match_count == 3
        assert wins[0].multiplier == NEON_CLASSIC.symbol_by_id(SymbolId.BELL).payout_for_count(3)

    def test_four_of_kind_pays_on_active_line(self) -> None:
        engine = make_engine()
        grid = (
            (SymbolId.CHERRY, SymbolId.CHERRY, SymbolId.CHERRY, SymbolId.CHERRY, SymbolId.BELL),
            (SymbolId.BELL, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL),
            (SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.CHERRY),
            (SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON),
        )
        wins = engine._evaluate_paylines(grid, active_line_count=1)
        assert len(wins) == 1
        assert wins[0].symbol == SymbolId.CHERRY
        assert wins[0].match_count == 4
        assert wins[0].multiplier == NEON_CLASSIC.symbol_by_id(SymbolId.CHERRY).payout_for_count(4)

    def test_five_of_kind_uses_five_symbol_payout(self) -> None:
        engine = make_engine()
        grid = (
            (SymbolId.CROWN, SymbolId.CROWN, SymbolId.CROWN, SymbolId.CROWN, SymbolId.CROWN),
            (SymbolId.BELL, SymbolId.LEMON, SymbolId.GEM, SymbolId.CHERRY, SymbolId.BELL),
            (SymbolId.LEMON, SymbolId.GEM, SymbolId.CHERRY, SymbolId.BELL, SymbolId.LEMON),
            (SymbolId.GEM, SymbolId.CHERRY, SymbolId.BELL, SymbolId.LEMON, SymbolId.GEM),
        )
        wins = engine._evaluate_paylines(grid, active_line_count=1)
        assert len(wins) == 1
        assert wins[0].symbol == SymbolId.CROWN
        assert wins[0].match_count == 5
        assert wins[0].multiplier == NEON_CLASSIC.symbol_by_id(SymbolId.CROWN).payout_for_count(5)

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

    def test_wild_substitutes_for_best_symbol(self) -> None:
        engine = SlotEngine(SHAMROCK_SPINS, seed=1)
        grid = (
            (SymbolId.WILD, SymbolId.COIN, SymbolId.COIN, SymbolId.COIN, SymbolId.HAT),
            (SymbolId.HAT, SymbolId.HAT, SymbolId.SHAMROCK, SymbolId.CLOVER, SymbolId.COIN),
            (SymbolId.COIN, SymbolId.SHAMROCK, SymbolId.RAINBOW, SymbolId.HAT, SymbolId.CLOVER),
            (SymbolId.RAINBOW, SymbolId.COIN, SymbolId.CLOVER, SymbolId.COIN, SymbolId.SHAMROCK),
        )
        wins = engine._evaluate_paylines(grid, active_line_count=1)
        assert len(wins) == 1
        assert wins[0].symbol == SymbolId.COIN
        assert wins[0].match_count == 4

    def test_wild_does_not_substitute_scatter_symbol(self) -> None:
        engine = SlotEngine(SHAMROCK_SPINS, seed=1)
        grid = (
            (SymbolId.WILD, SymbolId.CLOVER, SymbolId.CLOVER, SymbolId.CLOVER, SymbolId.HAT),
            (SymbolId.HAT, SymbolId.HAT, SymbolId.SHAMROCK, SymbolId.CLOVER, SymbolId.COIN),
            (SymbolId.COIN, SymbolId.SHAMROCK, SymbolId.RAINBOW, SymbolId.HAT, SymbolId.CLOVER),
            (SymbolId.RAINBOW, SymbolId.COIN, SymbolId.CLOVER, SymbolId.COIN, SymbolId.SHAMROCK),
        )
        wins = engine._evaluate_paylines(grid, active_line_count=1)
        assert not wins

    def test_hold_and_spin_triggers_on_five_clovers(self) -> None:
        engine = SlotEngine(SHAMROCK_SPINS, seed=1)
        grid = (
            (SymbolId.CLOVER, SymbolId.CLOVER, SymbolId.CLOVER, SymbolId.HAT, SymbolId.CLOVER),
            (SymbolId.HAT, SymbolId.SHAMROCK, SymbolId.COIN, SymbolId.RAINBOW, SymbolId.CLOVER),
            (SymbolId.COIN, SymbolId.RAINBOW, SymbolId.HAT, SymbolId.COIN, SymbolId.SHAMROCK),
            (SymbolId.RAINBOW, SymbolId.COIN, SymbolId.HAT, SymbolId.SHAMROCK, SymbolId.COIN),
        )
        bonus_triggered, bonus_active, _, initial, values, respins_left = engine._start_hold_and_spin(
            grid,
            total_bet=50,
        )
        assert bonus_triggered
        assert bonus_active
        assert initial >= 5
        assert len(values) == initial
        assert respins_left == 3

    def test_clover_jackpot_values_scale_with_total_bet(self) -> None:
        grid = (
            (SymbolId.CLOVER, SymbolId.CLOVER, SymbolId.CLOVER, SymbolId.CLOVER, SymbolId.CLOVER),
            (SymbolId.HAT, SymbolId.SHAMROCK, SymbolId.COIN, SymbolId.RAINBOW, SymbolId.COIN),
            (SymbolId.COIN, SymbolId.RAINBOW, SymbolId.HAT, SymbolId.COIN, SymbolId.SHAMROCK),
            (SymbolId.RAINBOW, SymbolId.COIN, SymbolId.HAT, SymbolId.SHAMROCK, SymbolId.COIN),
        )
        low_values = SlotEngine(SHAMROCK_SPINS, seed=7)._start_hold_and_spin(grid, total_bet=10)[4]
        high_values = SlotEngine(SHAMROCK_SPINS, seed=7)._start_hold_and_spin(grid, total_bet=50)[4]

        assert len(low_values) == len(high_values)
        assert tuple(value.amount for value in high_values) == tuple(
            value.amount * 5 for value in low_values
        )

    def test_clover_jackpot_tiers_match_current_total_bet_targets(self) -> None:
        rule = SHAMROCK_SPINS.features.hold_and_spin_rules[0]
        resolved = {
            tier.name: tier.resolve_amount(total_bet=50)
            for tier in rule.jackpot_tiers
        }

        assert resolved == {
            "mini": 50,
            "medium": 100,
            "large": 500,
            "jackpot": 7500,
        }

    def test_clover_five_symbol_trigger_probability_is_not_too_high(self) -> None:
        clover_weight = SHAMROCK_SPINS.symbol_by_id(SymbolId.CLOVER).weight
        total_weight = sum(symbol.weight for symbol in SHAMROCK_SPINS.symbols)
        p = clover_weight / total_weight
        trigger_probability = sum(
            comb(20, k) * (p**k) * ((1 - p) ** (20 - k))
            for k in range(5, 21)
        )
        assert trigger_probability < 0.15

    def test_book_of_ra_does_not_use_hold_and_spin_bonus(self) -> None:
        result = SlotEngine(NEON_CLASSIC, seed=42).spin()
        assert not result.bonus_triggered
        assert result.bonus_payout == 0
        assert result.bonus_values == ()

    def test_book_of_ra_has_broader_symbol_roster(self) -> None:
        assert len(NEON_CLASSIC.symbols) >= 10

    def test_book_of_ra_three_books_awards_eight_free_spins(self) -> None:
        engine = SlotEngine(NEON_CLASSIC, seed=3)
        grid = (
            (SymbolId.BOOK, SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.BOOK),
            (SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN),
            (SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL),
            (SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.BOOK, SymbolId.CHERRY),
        )
        engine._roll_grid = lambda: grid

        result = engine.spin(active_line_count=1, total_bet=50)

        assert result.free_spins_awarded == 8
        state = result.feature_states["free_spins:book"]
        assert state["trigger_symbol"] == SymbolId.BOOK.value
        assert state["effect_kind"] == "expanding_symbol"
        assert state["expanding_symbol"] in {
            SymbolId.BELL.value,
            SymbolId.CHERRY.value,
            SymbolId.LEMON.value,
            SymbolId.GEM.value,
            SymbolId.CROWN.value,
            SymbolId.SCARAB.value,
            SymbolId.MAP.value,
            SymbolId.RING.value,
            SymbolId.STATUE.value,
            SymbolId.TORCH.value,
        }

    def test_book_of_ra_three_books_on_two_reels_does_not_trigger(self) -> None:
        engine = SlotEngine(NEON_CLASSIC, seed=3)
        grid = (
            (SymbolId.BOOK, SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.BOOK),
            (SymbolId.BOOK, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN),
            (SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL),
            (SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON),
        )
        engine._roll_grid = lambda: grid

        result = engine.spin(active_line_count=1, total_bet=50)

        assert result.free_spins_awarded == 0
        assert "free_spins:book" not in result.feature_states

    def test_book_of_ra_book_symbol_does_not_auto_expand_reel(self) -> None:
        engine = SlotEngine(NEON_CLASSIC, seed=12)
        grid = (
            (SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN),
            (SymbolId.CHERRY, SymbolId.BOOK, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL),
            (SymbolId.LEMON, SymbolId.CHERRY, SymbolId.CROWN, SymbolId.BELL, SymbolId.GEM),
            (SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.LEMON, SymbolId.CHERRY),
        )
        engine._roll_grid = lambda: grid

        result = engine.spin(active_line_count=1, total_bet=50)

        assert result.grid == grid
        assert "free_spins:book" not in result.feature_states

    def test_book_of_ra_expanding_symbol_expands_full_reel_during_free_spins(self) -> None:
        engine = SlotEngine(NEON_CLASSIC, seed=9)
        grid = (
            (SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN),
            (SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL),
            (SymbolId.LEMON, SymbolId.CHERRY, SymbolId.CROWN, SymbolId.BELL, SymbolId.GEM),
            (SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.LEMON, SymbolId.CHERRY),
        )
        engine._roll_grid = lambda: grid

        result = engine.spin(
            active_line_count=1,
            total_bet=50,
            free_spin_feature_state={
                "feature_key": "free_spins:book",
                "effect_kind": "expanding_symbol",
                "expanding_symbol": SymbolId.CHERRY.value,
            },
        )

        expected_expanded_cols = {0, 1, 4}
        for col in expected_expanded_cols:
            for row in range(NEON_CLASSIC.rows):
                assert result.grid[row][col] == SymbolId.CHERRY
        for row in range(NEON_CLASSIC.rows):
            assert result.grid[row][1] == SymbolId.CHERRY
        assert result.feature_states["free_spins:book"]["expanded_reels"] == len(expected_expanded_cols)

    def test_book_of_ra_base_game_does_not_expand_symbols_without_feature_state(self) -> None:
        engine = SlotEngine(NEON_CLASSIC, seed=9)
        grid = (
            (SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN),
            (SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL),
            (SymbolId.LEMON, SymbolId.CHERRY, SymbolId.CROWN, SymbolId.BELL, SymbolId.GEM),
            (SymbolId.GEM, SymbolId.CROWN, SymbolId.BELL, SymbolId.LEMON, SymbolId.CHERRY),
        )
        engine._roll_grid = lambda: grid

        result = engine.spin(active_line_count=1, total_bet=50)

        assert result.grid == grid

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
        session.set_active_lines(5)
        initial = session.wallet.balance
        outcome = session.spin()
        spin_cost = session.bet * session.active_lines
        if outcome.payout == 0:
            assert outcome.wallet_after.balance == initial - spin_cost
        else:
            assert outcome.wallet_after.balance == initial - spin_cost + outcome.payout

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

    def test_line_presets_include_50(self) -> None:
        session = self._session()
        assert 50 in session.line_presets

    def test_line_presets_include_single_line_mode(self) -> None:
        session = self._session()
        assert 1 in session.line_presets

    def test_bet_presets_match_expected_values(self) -> None:
        assert NEON_CLASSIC.bet_presets == (1, 2, 5, 10, 20, 25, 50, 100)

    def test_adjust_bet_preset_moves_between_presets(self) -> None:
        session = self._session(bet=5)
        session.adjust_bet_preset(1)
        assert session.bet == 10
        session.adjust_bet_preset(-1)
        assert session.bet == 5

    def test_set_bet_snaps_to_nearest_preset(self) -> None:
        session = self._session(bet=1)
        session.set_bet(23)
        assert session.bet == 25

    def test_session_defaults_to_lowest_line_preset(self) -> None:
        session = self._session()
        assert session.active_lines == session.line_presets[0]

    def test_total_bet_is_per_line_times_active_lines(self) -> None:
        session = self._session(bet=25)
        session.set_active_lines(10)
        assert session.total_bet == 250

    def test_free_spin_is_consumed_without_wallet_debit(self) -> None:
        session = SlotSession(
            engine=SlotEngine(SHAMROCK_SPINS, seed=2),
            wallet=Wallet(balance=500),
            bet=10,
        )
        session.set_active_lines(1)
        session._free_spins_remaining = 1

        before = session.wallet.balance
        outcome = session.spin()

        assert outcome.used_free_spin
        assert outcome.spin_cost == 0
        assert outcome.wallet_after.balance >= before

    def test_bet_and_lines_are_locked_during_free_spins(self) -> None:
        session = SlotSession(
            engine=SlotEngine(SHAMROCK_SPINS, seed=2),
            wallet=Wallet(balance=500),
            bet=10,
        )
        session.set_active_lines(10)
        starting_bet = session.bet
        starting_lines = session.active_lines
        session._free_spins_remaining = 3

        session.adjust_bet_preset(1)
        session.adjust_active_lines(1)

        assert session.bet == starting_bet
        assert session.active_lines == starting_lines

    def test_secret_guarantee_forces_next_spin_to_award_bonus(self) -> None:
        class SequenceEngine:
            def __init__(self) -> None:
                self._config = SHAMROCK_SPINS
                self.calls = 0

            def spin(
                self,
                active_line_count: int | None = None,
                total_bet: int = 1,
                free_spin_feature_state: dict[str, str | int | bool] | None = None,
            ) -> SpinResult:
                self.calls += 1
                empty_grid = tuple(
                    tuple(SymbolId.COIN for _ in range(SHAMROCK_SPINS.cols))
                    for _ in range(SHAMROCK_SPINS.rows)
                )
                if self.calls == 1:
                    return SpinResult(grid=empty_grid, wins=(), total_multiplier=0, free_spins_awarded=0)
                return SpinResult(
                    grid=empty_grid,
                    wins=(),
                    total_multiplier=0,
                    free_spins_awarded=0,
                    bonus_triggered=True,
                    bonus_payout=500,
                )

        engine = SequenceEngine()
        session = SlotSession(engine=engine, wallet=Wallet(balance=500), bet=10)
        session.arm_guaranteed_next_free_spin()

        outcome = session.spin()

        assert engine.calls == 2
        assert outcome.result.bonus_triggered
        assert outcome.result.bonus_payout == 500

    def test_book_of_ra_expanding_symbol_context_persists_across_retrigger(self) -> None:
        class SequenceEngine:
            def __init__(self) -> None:
                self._config = NEON_CLASSIC
                self.calls = 0
                self.feature_states_seen: list[dict[str, str | int | bool] | None] = []

            def spin(
                self,
                active_line_count: int | None = None,
                total_bet: int = 1,
                free_spin_feature_state: dict[str, str | int | bool] | None = None,
            ) -> SpinResult:
                self.calls += 1
                self.feature_states_seen.append(free_spin_feature_state)
                empty_grid = tuple(
                    tuple(SymbolId.BELL for _ in range(NEON_CLASSIC.cols))
                    for _ in range(NEON_CLASSIC.rows)
                )
                if self.calls == 1:
                    return SpinResult(
                        grid=empty_grid,
                        wins=(),
                        total_multiplier=0,
                        free_spins_awarded=10,
                        feature_states={
                            "free_spins:book": {
                                "trigger_symbol": SymbolId.BOOK.value,
                                "free_spins_awarded": 10,
                                "effect_kind": "expanding_symbol",
                                "expanding_symbol": SymbolId.GEM.value,
                            },
                        },
                    )
                if self.calls == 2:
                    return SpinResult(
                        grid=empty_grid,
                        wins=(),
                        total_multiplier=0,
                        free_spins_awarded=5,
                        feature_states={
                            "free_spins:book": {
                                "trigger_symbol": SymbolId.BOOK.value,
                                "free_spins_awarded": 5,
                                "effect_kind": "expanding_symbol",
                                "expanding_symbol": SymbolId.CROWN.value,
                            },
                        },
                    )
                return SpinResult(
                    grid=empty_grid,
                    wins=(),
                    total_multiplier=0,
                    free_spins_awarded=0,
                    feature_states={
                        "free_spins:book": {
                            "feature_key": "free_spins:book",
                            "effect_kind": "expanding_symbol",
                            "expanding_symbol": (
                                free_spin_feature_state["expanding_symbol"]
                                if free_spin_feature_state is not None
                                else ""
                            ),
                        },
                    },
                )

        engine = SequenceEngine()
        session = SlotSession(engine=engine, wallet=Wallet(balance=500), bet=10)

        paid = session.spin()
        assert not paid.used_free_spin
        assert session.free_spins_remaining == 10

        first_free = session.spin()
        assert first_free.used_free_spin
        assert engine.feature_states_seen[1] is not None
        assert engine.feature_states_seen[1]["expanding_symbol"] == SymbolId.GEM.value

        second_free = session.spin()
        assert second_free.used_free_spin
        assert engine.feature_states_seen[2] is not None
        assert engine.feature_states_seen[2]["expanding_symbol"] == SymbolId.GEM.value

    def test_book_of_ra_free_spins_are_capped(self) -> None:
        class CappedEngine:
            def __init__(self) -> None:
                self._config = NEON_CLASSIC

            def spin(
                self,
                active_line_count: int | None = None,
                total_bet: int = 1,
                free_spin_feature_state: dict[str, str | int | bool] | None = None,
            ) -> SpinResult:
                empty_grid = tuple(
                    tuple(SymbolId.BELL for _ in range(NEON_CLASSIC.cols))
                    for _ in range(NEON_CLASSIC.rows)
                )
                return SpinResult(
                    grid=empty_grid,
                    wins=(),
                    total_multiplier=0,
                    free_spins_awarded=16,
                    feature_states={
                        "free_spins:book": {
                            "trigger_symbol": SymbolId.BOOK.value,
                            "free_spins_awarded": 16,
                            "max_total_spins": 30,
                            "effect_kind": "expanding_symbol",
                            "expanding_symbol": SymbolId.GEM.value,
                        },
                    },
                )

        session = SlotSession(engine=CappedEngine(), wallet=Wallet(balance=1000), bet=10)
        session.spin()

        assert session.free_spins_remaining == 16

        session.spin()
        session.spin()

        assert session.free_spins_remaining == 30


class TestReelWidget:
    def test_highlight_styles_override_theme_and_clear_restores_it(self) -> None:
        reel = ReelWidget(0)

        reel.set_base_style("#123456", "#112233")
        assert reel.styles.css == "background: #112233;\nborder: heavy #123456;"

        reel.apply_win_classes({"hit-gem"})
        assert reel.styles.css == "background: #122F3D;\nborder: heavy #80DFFF;"

        reel.clear_win_classes()
        assert reel.styles.css == "background: #112233;\nborder: heavy #123456;"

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
