"""Offline windowed-sinc compensation for known FIR pipeline delay.

This helper is for reference measurements and offline alignment, not real-time
playback. It advances a delayed finite signal by a known non-negative delay and
returns only samples whose interpolation support lies fully inside the input.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class DelayCompensationResult:
    samples: tuple[float, ...]
    first_input_index: int
    delay_samples: float
    half_length: int


def _sinc(value: float) -> float:
    if abs(value) < 1e-14:
        return 1.0
    return math.sin(math.pi * value) / (math.pi * value)


def advance_fractional_delay(
        samples: Sequence[float], delay_samples: float,
        half_length: int = 32) -> DelayCompensationResult:
    """Advance a delayed signal by delay_samples using a Blackman-windowed sinc.

    For each retained integer output position n, the source is evaluated at
    n + delay_samples. Edge samples are omitted rather than padded or wrapped,
    avoiding invented boundary data and circular-convolution artifacts.
    """
    if not math.isfinite(delay_samples) or delay_samples < 0:
        raise ValueError("delay_samples must be finite and non-negative")
    if not isinstance(half_length, int) or half_length < 4:
        raise ValueError("half_length must be an integer >= 4")
    if not all(math.isfinite(float(value)) for value in samples):
        raise ValueError("samples must all be finite")
    advance = int(math.ceil(delay_samples))
    first = half_length
    stop = len(samples) - half_length - advance
    if stop <= first:
        raise ValueError("signal is too short for requested delay and filter support")

    # Exact integer shifts need no interpolation and should remain bit-exact.
    nearest_integer = round(delay_samples)
    if abs(delay_samples - nearest_integer) < 1e-14:
        integer_delay = int(nearest_integer)
        return DelayCompensationResult(
            tuple(float(samples[n + integer_delay]) for n in range(first, stop)),
            first, delay_samples, half_length)

    output = []
    for n in range(first, stop):
        position = n + delay_samples
        center = math.floor(position)
        weighted = 0.0
        weight_sum = 0.0
        for index in range(center - half_length + 1, center + half_length + 1):
            distance = position - index
            normalized = distance / half_length
            if abs(normalized) >= 1.0:
                continue
            # Blackman window centered at the fractional evaluation position.
            window = (0.42 + 0.5 * math.cos(math.pi * normalized)
                      + 0.08 * math.cos(2.0 * math.pi * normalized))
            weight = _sinc(distance) * window
            weighted += float(samples[index]) * weight
            weight_sum += weight
        if abs(weight_sum) < 1e-15:
            raise ArithmeticError("fractional-delay interpolation weights are singular")
        output.append(weighted / weight_sum)

    return DelayCompensationResult(tuple(output), first, delay_samples, half_length)
