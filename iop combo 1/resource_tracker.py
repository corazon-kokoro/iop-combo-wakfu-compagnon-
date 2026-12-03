from __future__ import annotations

from typing import Tuple


ResourceCost = Tuple[int, int, int]


class ResourceTracker:
    def __init__(self, pa: int, pm: int, pw: int) -> None:
        self._turn_start = self._normalize((pa, pm, pw))
        self._remaining = self._turn_start

    @property
    def remaining(self) -> ResourceCost:
        return self._remaining

    def configure(self, pa: int, pm: int, pw: int) -> None:
        self._turn_start = self._normalize((pa, pm, pw))
        self.reset_turn()

    def spend(self, cost: ResourceCost) -> None:
        self._remaining = tuple(
            max(0, available - max(0, amount))
            for available, amount in zip(self._remaining, cost)
        )

    def reset_turn(self) -> None:
        self._remaining = self._turn_start

    @staticmethod
    def _normalize(resources: ResourceCost) -> ResourceCost:
        return tuple(max(0, int(amount)) for amount in resources)
