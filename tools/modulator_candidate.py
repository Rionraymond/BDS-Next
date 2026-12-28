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


def process(samples: Iterable[float], config: ModulatorConfig) -> ModulatorResult:
    """Process high-rate normalized samples with persistent second-order state.

    The quantizer is ternary {-1, 0, +1}. No state clamp is applied: excursions
    beyond state_limit are counted as overload events and remain visible.
    """
    if config.osr not in (32, 64):
        raise ValueError("candidate OSR must be 32 or 64")
    if not all(math.isfinite(v) for v in
               (config.feedback_1, config.feedback_2, config.state_limit)):
        raise ValueError("modulator parameters must be finite")
    if config.state_limit <= 0:
        raise ValueError("state limit must be positive")

    s1 = s2 = 0.0
    peak1 = peak2 = 0.0
    overloads = clipped = 0
    symbols: list[int] = []
    counts = {-1: 0, 0: 0, 1: 0}

    for raw in samples:
        x = float(raw)
        if not math.isfinite(x) or abs(x) > 1.0:
            raise ValueError("input must be finite and normalized to [-1, 1]")
        if abs(x) > 0.95:
            clipped += 1
        v = x + config.feedback_1 * s1 + config.feedback_2 * s2
        q = _quantize(v)
        error = v - q
        s2, s1 = s1, error
        peak1 = max(peak1, abs(s1))
        peak2 = max(peak2, abs(s2))
        if max(abs(s1), abs(s2)) > config.state_limit:
            overloads += 1
        symbols.append(q)
        counts[q] += 1

    return ModulatorResult(tuple(symbols), peak1, peak2, overloads, clipped,
                           counts[-1], counts[0], counts[1])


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
