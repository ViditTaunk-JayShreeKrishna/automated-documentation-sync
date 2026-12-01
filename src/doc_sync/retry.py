"""Bounded retry policy for explicitly recoverable operation failures."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable, TypeVar


T = TypeVar("T")


class RetryableError(Exception):
    """A temporary failure safe to retry for the affected operation."""


class RetryExhausted(RuntimeError):
    """Raised after the configured total attempt limit has been reached."""

    def __init__(self, attempts: int) -> None:
        self.attempts = attempts
        super().__init__(f"Recoverable operation failed after {attempts} total attempts")


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay: float = 0.25
    max_delay: float = 2.0
    sleep: Callable[[float], None] = time.sleep

    def __post_init__(self) -> None:
        if not 1 <= self.max_attempts <= 3:
            raise ValueError("max_attempts must be between 1 and 3 total attempts")
        if self.base_delay < 0 or self.max_delay < 0:
            raise ValueError("Retry delays cannot be negative")

    def run(self, operation: Callable[[], T]) -> T:
        for attempt in range(1, self.max_attempts + 1):
            try:
                return operation()
            except RetryableError:
                if attempt == self.max_attempts:
                    raise RetryExhausted(attempt) from None
                delay = min(self.base_delay * (2 ** (attempt - 1)), self.max_delay)
                self.sleep(delay)
        raise AssertionError("unreachable retry state")
