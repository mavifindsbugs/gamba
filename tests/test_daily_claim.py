from __future__ import annotations

import json
from datetime import date

from casino.data import CasinoState, can_claim_daily, load_state, local_today_iso, save_state


def test_load_state_defaults_when_file_is_missing(monkeypatch, tmp_path) -> None:
    state_file = tmp_path / "state.json"
    monkeypatch.setattr("casino.data._STATE_FILE", state_file)

    state = load_state()

    assert state.balance == 2_000
    assert state.last_daily_claim_date is None


def test_load_state_supports_legacy_balance_only_format(monkeypatch, tmp_path) -> None:
    state_file = tmp_path / "state.json"
    state_file.write_text(json.dumps({"balance": 4_321}))
    monkeypatch.setattr("casino.data._STATE_FILE", state_file)

    state = load_state()

    assert state.balance == 4_321
    assert state.last_daily_claim_date is None


def test_save_state_round_trip(monkeypatch, tmp_path) -> None:
    state_file = tmp_path / "state.json"
    monkeypatch.setattr("casino.data._STATE_FILE", state_file)

    save_state(CasinoState(balance=5_555, last_daily_claim_date="2026-05-06"))
    loaded = load_state()

    assert loaded.balance == 5_555
    assert loaded.last_daily_claim_date == "2026-05-06"


def test_can_claim_daily_allows_first_claim() -> None:
    assert can_claim_daily(None, today="2026-05-06")


def test_can_claim_daily_blocks_same_day() -> None:
    assert not can_claim_daily("2026-05-06", today="2026-05-06")


def test_can_claim_daily_allows_next_day() -> None:
    assert can_claim_daily("2026-05-05", today="2026-05-06")


def test_can_claim_daily_treats_malformed_date_as_claimable() -> None:
    assert can_claim_daily("not-a-date", today="2026-05-06")


def test_local_today_iso_matches_local_date() -> None:
    assert local_today_iso() == date.today().isoformat()
