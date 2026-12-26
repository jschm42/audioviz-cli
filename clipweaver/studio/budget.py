"""Keeps the cost of AI calls below a limit and records every call."""

from __future__ import annotations

import json
import threading
import time
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, TypeVar

import anthropic
import openai

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from clipweaver.studio.models import Model, OnUsage

T = TypeVar("T")


class BudgetError(RuntimeError):
    """Raised when one more call could exceed the limit."""


class Budget:
    def __init__(self, calls_file: Callable[[], Path], max_cost: float) -> None:
        self._calls_file = calls_file
        self.max_cost = max_cost
        self._reserved = 0.0
        self._lock = threading.Condition()

    def calls(self) -> list[dict[str, Any]]:
        with self._lock:
            file = self._calls_file()
            if not file.exists():
                return []
            return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]

    def spent(self) -> float:
        return sum(call["cost"] for call in self.calls())

    def run(self, model: Model, info: dict[str, Any], call: Callable[[OnUsage], T]) -> T:
        """Runs one call. It gets a function that it has to give the token usage and the cost."""
        entry: dict[str, Any] = {**info, "model": model.name, "cost": model.reserve}
        with self._reserve(model.reserve):
            started = time.monotonic()
            try:
                return call(lambda usage, cost: entry.update(usage, cost=cost))
            except (anthropic.APIStatusError, openai.APIStatusError):
                entry["cost"] = 0.0  # the API refused the request
                raise
            finally:
                # Without usage data (lost connection) the worst case counts as spent.
                entry["seconds"] = round(time.monotonic() - started, 1)
                with self._lock:
                    file = self._calls_file()
                    file.parent.mkdir(parents=True, exist_ok=True)
                    with file.open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps(entry) + "\n")

    def _fits(self, reserve: float) -> bool:
        # Free models, such as local ones, still work when the limit is reached.
        return reserve == 0 or self.spent() + self._reserved + reserve <= self.max_cost

    @contextmanager
    def _reserve(self, reserve: float) -> Iterator[None]:
        with self._lock:
            # Running calls usually cost far less than reserved, so wait for them first.
            self._lock.wait_for(lambda: self._reserved == 0 or self._fits(reserve))
            if not self._fits(reserve):
                raise BudgetError(
                    f"Kostengrenze von {self.max_cost:.2f} $ erreicht "
                    f"({self.spent():.2f} $ ausgegeben, ein Aufruf kann bis zu "
                    f"{reserve:.2f} $ kosten)"
                )
            self._reserved += reserve
        try:
            yield
        finally:
            with self._lock:
                self._reserved = max(0.0, round(self._reserved - reserve, 9))
                self._lock.notify_all()
