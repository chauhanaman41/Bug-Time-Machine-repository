"""Source vs synthetic dependency interfaces for `demo_orders`."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


class InventoryDependency(Protocol):
    def check_stock(self, sku_code: str, quantity: int) -> str: ...


@dataclass
class SyntheticInventoryClient:
    """Offline synthetic inventory double with call tracking and reset."""

    outcomes: tuple[str, ...] = ("ok",)
    calls: list[tuple[str, int]] = field(default_factory=list)
    _idx: int = 0

    def check_stock(self, sku_code: str, quantity: int) -> str:
        self.calls.append((sku_code, quantity))
        if self._idx < len(self.outcomes):
            outcome = self.outcomes[self._idx]
        else:
            outcome = self.outcomes[-1] if self.outcomes else "ok"
        self._idx += 1
        return outcome

    def reset(self, outcomes: tuple[str, ...] = ("ok",)) -> None:
        self.outcomes = outcomes
        self.calls.clear()
        self._idx = 0
