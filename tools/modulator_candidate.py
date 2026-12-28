"""Experimental independent second-order ternary error-feedback candidates.

This is a research model only. Inputs are already at the modulator rate; this
module does not interpolate PCM, pack BDSN symbols, or define production DSP.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class ModulatorConfig:
    name: str
    osr: int
    feedback_1: float
    feedback_2: float
    state_limit: float = 16.0


# Separate exploratory parameter sets. Neither is a frozen/approved design.
BDS4_CANDIDATE = ModulatorConfig("BDS4-EF2-A", 32, 2.0, -1.0)
BDS8_CANDIDATE = ModulatorConfig("BDS8-EF2-B", 64, 1.875, -0.875)


@dataclass(frozen=True)
class ModulatorResult:
    symbols: tuple[int, ...]
    peak_state_1: float
    peak_state_2: float
    overload_count: int
    clipped_input_count: int
    symbol_minus: int
    symbol_zero: int
    symbol_plus: int

    @property
    def symbol_mean(self) -> float:
        n = len(self.symbols)
        return sum(self.symbols) / n if n else 0.0


def _quantize(value: float) -> int:
    if value > 0.5:
        return 1
    if value < -0.5:
        return -1
    return 0


class TernaryModulator:
    """Stateful per-channel reference context; state persists between chunks."""

    def __init__(self, config: ModulatorConfig):
        if config.osr not in (32, 64):
            raise ValueError("candidate OSR must be 32 or 64")
        if not all(math.isfinite(v) for v in
                   (config.feedback_1, config.feedback_2, config.state_limit)):
            raise ValueError("modulator parameters must be finite")
        if config.state_limit <= 0:
            raise ValueError("state limit must be positive")
        self.config = config
        self.s1 = self.s2 = 0.0
        self.peak1 = self.peak2 = 0.0
        self.overloads = self.clipped = 0

    def reset(self) -> None:
        self.s1 = self.s2 = 0.0
        self.peak1 = self.peak2 = 0.0
        self.overloads = self.clipped = 0

    def process(self, samples: Iterable[float]) -> ModulatorResult:
        """Process one chunk and retain loop-filter state for the next chunk.

        Peak-state and overload diagnostics are cumulative for this context;
        symbol counts and returned symbols describe only this chunk.
        """
        symbols: list[int] = []
        counts = {-1: 0, 0: 0, 1: 0}
        for raw in samples:
            x = float(raw)
            if not math.isfinite(x) or abs(x) > 1.0:
                raise ValueError("input must be finite and normalized to [-1, 1]")
            if abs(x) > 0.95:
                self.clipped += 1
            v = (x + self.config.feedback_1 * self.s1
                 + self.config.feedback_2 * self.s2)
            q = _quantize(v)
            error = v - q
            self.s2, self.s1 = self.s1, error
            self.peak1 = max(self.peak1, abs(self.s1))
            self.peak2 = max(self.peak2, abs(self.s2))
            if max(abs(self.s1), abs(self.s2)) > self.config.state_limit:
                self.overloads += 1
            symbols.append(q)
            counts[q] += 1

        return ModulatorResult(tuple(symbols), self.peak1, self.peak2,
                               self.overloads, self.clipped,
                               counts[-1], counts[0], counts[1])


def process(samples: Iterable[float], config: ModulatorConfig) -> ModulatorResult:
    """Convenience one-shot wrapper; use TernaryModulator for streaming."""
    return TernaryModulator(config).process(samples)

def repeat_pcm(samples: Iterable[float], osr: int) -> tuple[float, ...]:
    """Zero-order-hold PCM to modulator-rate reference, for isolated tests only."""
    if osr not in (32, 64):
        raise ValueError("OSR must be 32 or 64")
    output = []
    for sample in samples:
        x = float(sample)
        if not math.isfinite(x) or abs(x) > 1.0:
            raise ValueError("input must be finite and normalized to [-1, 1]")
        output.extend((x,) * osr)
    return tuple(output)
