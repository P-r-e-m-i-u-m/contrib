"""Data shapes shared between the scorer and the CLI."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Signal:
    """One explainable factor behind a score."""

    name: str
    weight: float
    value: float
    detail: str

    @property
    def contribution(self) -> float:
        return self.weight * self.value


@dataclass
class ScoredIssue:
    repo: str
    number: int
    title: str
    url: str
    signals: list[Signal] = field(default_factory=list)

    @property
    def score(self) -> int:
        return round(100 * sum(signal.contribution for signal in self.signals))

    def top_signals(self, count: int = 3) -> list[Signal]:
        return sorted(self.signals, key=lambda signal: signal.contribution, reverse=True)[:count]
