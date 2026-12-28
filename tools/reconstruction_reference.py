"""Experimental FIR reconstruction and decimation reference for ternary streams."""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Iterable
from fir_design import design_interpolator

@dataclass(frozen=True)
class ReconstructionResult:
    samples: tuple[float, ...]
    high_rate_symbols_processed: int
    output_frames_emitted: int

class TernaryReconstructor:
    """Stateful linear-phase FIR decimator with bounded ring-buffer history."""
    def __init__(self, osr: int, input_sample_rate: int,
                 source_cutoff_hz: float | None = None,
                 transition_hz: float | None = None,
                 attenuation_db: float = 80.0):
        if not isinstance(input_sample_rate, int) or input_sample_rate <= 0:
            raise ValueError("input sample rate must be a positive integer")
        if osr not in (32, 64):
            raise ValueError("OSR must be 32 or 64")
        nyquist = input_sample_rate / 2.0
        if source_cutoff_hz is None:
            if transition_hz is None:
                transition = (min(nyquist * 0.10, nyquist - 20000.0)
                              if input_sample_rate >= 44100
                              else nyquist * 0.10)
            else:
                transition = float(transition_hz)
            cutoff = nyquist - transition
            if nyquist > 20000.0:
                cutoff = max(20000.0, cutoff)
                transition = nyquist - cutoff
        else:
            cutoff = float(source_cutoff_hz)
            available = nyquist - cutoff
            transition = (min(nyquist * 0.10, available)
                          if transition_hz is None else float(transition_hz))
        if not math.isfinite(cutoff) or not 0 < cutoff < nyquist:
            raise ValueError("reconstruction passband cutoff must be below PCM Nyquist")
        if not math.isfinite(transition) or transition <= 0:
            raise ValueError("transition width must be finite and positive")
        stop = cutoff + transition
        if stop > nyquist + 1e-9:
            raise ValueError("reconstruction transition must end at or below PCM Nyquist")
        candidate = design_interpolator(osr, attenuation_db,
                                        cutoff / nyquist, stop / nyquist)
        self.osr = osr
        self.input_sample_rate = input_sample_rate
        self.source_cutoff_hz = cutoff
        self.transition_hz = transition
        self.stopband_edge_hz = stop
        self.taps = tuple(value / osr for value in candidate.taps)
        self.passband_ripple_db = candidate.passband_ripple_db
        self.stopband_attenuation_db = candidate.stopband_attenuation_db
        self.dc_gain = sum(self.taps)
        self.group_delay_high_rate_samples = (len(self.taps) - 1) / 2.0
        self.decimation_phase = int(round(self.group_delay_high_rate_samples)) % osr
        self.group_delay_input_samples = (
            self.group_delay_high_rate_samples - self.decimation_phase) / osr
        self._history = [0.0] * len(self.taps)
        self._write_index = 0
        self._input_count = 0
        self._output_count = 0
        self._flushed = False

    def reset(self) -> None:
        self._history = [0.0] * len(self.taps)
        self._write_index = self._input_count = self._output_count = 0
        self._flushed = False

    def process(self, symbols: Iterable[int | float]) -> ReconstructionResult:
        if self._flushed:
            raise RuntimeError("cannot process symbols after flush; reset first")
        output: list[float] = []
        for raw in symbols:
            value = float(raw)
            if not math.isfinite(value) or value not in (-1.0, 0.0, 1.0):
                raise ValueError("reconstruction input must contain finite ternary symbols")
            self._history[self._write_index] = value
            if self._input_count % self.osr == self.decimation_phase:
                acc = 0.0
                index = self._write_index
                for coefficient in self.taps:
                    acc += coefficient * self._history[index]
                    index -= 1
                    if index < 0:
                        index = len(self._history) - 1
                output.append(acc)
                self._output_count += 1
            self._write_index = (self._write_index + 1) % len(self._history)
            self._input_count += 1
        return ReconstructionResult(tuple(output), self._input_count, self._output_count)

    def flush(self) -> ReconstructionResult:
        """Drain the FIR history with zeros after the final real symbol.

        The returned samples are the complete reconstruction tail. Calling flush
        again is harmless and returns an empty result; reset() starts a new stream.
        The zero symbols are counted in high_rate_symbols_processed.
        """
        if self._flushed:
            return ReconstructionResult((), self._input_count, self._output_count)
        tail = self.process((0,) * (len(self.taps) - 1))
        self._flushed = True
        return tail
