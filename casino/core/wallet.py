from __future__ import annotations

from pydantic import BaseModel, field_validator


class Wallet(BaseModel):
    balance: int = 0

    @field_validator("balance")
    @classmethod
    def balance_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("balance cannot be negative")
        return v

    def can_afford(self, amount: int) -> bool:
        return self.balance >= amount

    def debit(self, amount: int) -> Wallet:
        return Wallet(balance=max(0, self.balance - amount))

    def credit(self, amount: int) -> Wallet:
        return Wallet(balance=self.balance + amount)
