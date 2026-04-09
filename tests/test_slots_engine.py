from casino.games.slots.engine import PAYOUTS, SlotEngine


def test_evaluate_lines_rows_and_diagonal() -> None:
    engine = SlotEngine(seed=1)
    grid = (
        ("crown", "crown", "crown", "crown", "crown"),
        ("gem", "gem", "gem", "gem", "gem"),
        ("bell", "bell", "bell", "bell", "bell"),
        ("cherry", "cherry", "cherry", "cherry", "cherry"),
    )

    wins = engine.evaluate_lines(grid)
    assert len(wins) == 4
    assert {w.symbol for w in wins} == {"crown", "gem", "bell", "cherry"}


def test_spin_result_multiplier_non_negative() -> None:
    engine = SlotEngine(seed=33)
    result = engine.spin()
    assert result.total_multiplier >= 0


def test_known_diagonal_win_multiplier() -> None:
    engine = SlotEngine(seed=2)
    grid = (
        ("gem", "bell", "cherry", "lemon", "gem"),
        ("bell", "gem", "lemon", "gem", "bell"),
        ("cherry", "bell", "gem", "lemon", "cherry"),
        ("lemon", "cherry", "bell", "cherry", "lemon"),
    )

    wins = engine.evaluate_lines(grid)
    assert len(wins) == 1
    assert wins[0].symbol == "gem"
    assert wins[0].multiplier == PAYOUTS["gem"]
