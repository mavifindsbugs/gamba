from gamba.core.wallet import Wallet
from gamba.games.cards.application.session import BoosterSession
from gamba.games.cards.domain.config import STANDARD_BOOSTER
from gamba.games.cards.domain.engine import BoosterEngine
from gamba.games.cards.domain.models import Card, CardRarity, OpenResult


class TestBoosterEngine:
    def test_open_pack_uses_default_pack_size(self) -> None:
        result = BoosterEngine(STANDARD_BOOSTER, seed=7).open_pack()

        assert result.pack_size == STANDARD_BOOSTER.default_pack_size
        assert len(result.cards) == STANDARD_BOOSTER.default_pack_size

    def test_cards_are_sorted_with_rarest_last(self) -> None:
        engine = BoosterEngine(STANDARD_BOOSTER, seed=1)
        rarities = iter([
            CardRarity.LEGENDARY,
            CardRarity.COMMON,
            CardRarity.EPIC,
            CardRarity.UNCOMMON,
            CardRarity.RARE,
        ])
        engine._roll_rarity = lambda rng: next(rarities)
        engine._roll_attack = lambda rarity, rng: 30
        engine._roll_defense = lambda rarity, rng: 30
        engine._roll_finish = lambda rng: "normal"
        engine._roll_credit_value = lambda rarity, attack, defense, finish, rng: 100
        engine._generate_name = lambda rarity, rng: rarity.label
        engine._pick_illustration = lambda rarity, rng: ("  /\\  ", " /__\\ ", "  ||  ")

        result = engine.open_pack(5)

        assert [card.rarity for card in result.cards] == [
            CardRarity.COMMON,
            CardRarity.UNCOMMON,
            CardRarity.RARE,
            CardRarity.EPIC,
            CardRarity.LEGENDARY,
        ]

    def test_card_names_are_generated_from_random_pools(self) -> None:
        result = BoosterEngine(STANDARD_BOOSTER, seed=9).open_pack(5)

        assert all(card.name for card in result.cards)
        assert all(" " in card.name for card in result.cards)

    def test_higher_stats_give_higher_credit_within_rarity(self) -> None:
        engine = BoosterEngine(STANDARD_BOOSTER, seed=11)

        low_value = engine._roll_credit_value(
            CardRarity.RARE,
            attack=18,
            defense=18,
            finish="normal",
            rng=engine._random,
        )
        high_value = engine._roll_credit_value(
            CardRarity.RARE,
            attack=36,
            defense=36,
            finish="normal",
            rng=engine._random,
        )

        assert high_value >= low_value

    def test_holo_multiplier_is_greater_than_normal_value(self) -> None:
        engine = BoosterEngine(STANDARD_BOOSTER, seed=11)

        base = engine._roll_credit_value(
            CardRarity.LEGENDARY,
            attack=70,
            defense=70,
            finish="normal",
            rng=engine._random,
        )
        holo = engine._roll_credit_value(
            CardRarity.LEGENDARY,
            attack=70,
            defense=70,
            finish="holo",
            rng=engine._random,
        )

        assert holo > base

    def test_card_value_is_capped_at_500(self) -> None:
        engine = BoosterEngine(STANDARD_BOOSTER, seed=11)

        value = engine._roll_credit_value(
            CardRarity.LEGENDARY,
            attack=86,
            defense=86,
            finish="mythic",
            rng=engine._random,
        )

        assert value == 500

    def test_monte_carlo_rtp_is_in_normal_range(self) -> None:
        engine = BoosterEngine(STANDARD_BOOSTER, seed=42)
        samples = 120_000
        total_payout = 0
        for _ in range(samples):
            total_payout += engine.open_pack(5).total_credits

        expected_payout_per_pack = total_payout / samples
        rtp = expected_payout_per_pack / STANDARD_BOOSTER.pack_cost

        assert 0.90 <= rtp <= 1.00


class TestBoosterSession:
    def test_pack_cost_scales_with_adjusted_pack_size(self) -> None:
        session = BoosterSession(
            engine=BoosterEngine(STANDARD_BOOSTER, seed=3),
            wallet=Wallet(balance=1_000),
        )

        session.set_pack_size(6)

        assert session.pack_cost == 6
        assert session.can_open()

    def test_open_pack_updates_wallet_balance(self) -> None:
        engine = BoosterEngine(STANDARD_BOOSTER, seed=2)
        engine.open_pack = lambda pack_size: OpenResult(
            cards=(
                Card(
                    rarity=CardRarity.RARE,
                    name="Test Oracle of Dawn",
                    attack=24,
                    defense=19,
                    credit_value=700,
                    symbol="✶",
                    illustration=("   /\\   ", "  <==>  ", "   \\/   "),
                ),
            ),
            total_credits=700,
            pack_size=pack_size,
            pack_cost=STANDARD_BOOSTER.pack_cost_for_size(pack_size),
        )
        session = BoosterSession(engine=engine, wallet=Wallet(balance=1_000))

        outcome = session.open_pack()

        assert outcome.pack_cost == 5
        assert outcome.payout == 700
        assert outcome.wallet_after.balance == 1_695

    def test_open_pack_is_free_on_insufficient_balance(self) -> None:
        session = BoosterSession(
            engine=BoosterEngine(STANDARD_BOOSTER, seed=3),
            wallet=Wallet(balance=2),
        )

        outcome = session.open_pack()

        assert outcome.pack_cost == 0
        assert outcome.wallet_after.balance >= 2