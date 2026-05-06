"""Persistence helpers for casino state."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

_STATE_FILE = Path.home() / ".gamba" / "state.json"
_DEFAULT_BALANCE = 2_000


@dataclass(frozen=True)
class CasinoState:
    balance: int
    last_daily_claim_date: str | None = None


def local_today_iso() -> str:
    """Return the local calendar day as YYYY-MM-DD."""
    return date.today().isoformat()


def can_claim_daily(last_daily_claim_date: str | None, *, today: str | None = None) -> bool:
    """Return True when the daily bonus can be claimed for *today*."""
    if not last_daily_claim_date:
        return True

    candidate_today = today or local_today_iso()
    try:
        date.fromisoformat(last_daily_claim_date)
        date.fromisoformat(candidate_today)
    except ValueError:
        return True
    return last_daily_claim_date != candidate_today


def load_state() -> CasinoState:
    """Return saved casino state, with compatibility for old save formats."""
    try:
        data = json.loads(_STATE_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return CasinoState(balance=_DEFAULT_BALANCE)

    try:
        balance = int(data["balance"])
    except (TypeError, KeyError, ValueError):
        return CasinoState(balance=_DEFAULT_BALANCE)

    claim_date = data.get("last_daily_claim_date")
    if claim_date is not None and not isinstance(claim_date, str):
        claim_date = None
    return CasinoState(balance=balance, last_daily_claim_date=claim_date)


def save_state(state: CasinoState) -> None:
    """Persist full casino state to disk."""
    payload = {
        "balance": state.balance,
        "last_daily_claim_date": state.last_daily_claim_date,
    }
    _STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    _STATE_FILE.write_text(json.dumps(payload))


def load_balance() -> int:
    """Return the saved balance, or the default if no save file exists."""
    return load_state().balance


def save_balance(balance: int) -> None:
    """Persist *balance* to disk."""
    state = load_state()
    save_state(CasinoState(balance=balance, last_daily_claim_date=state.last_daily_claim_date))
