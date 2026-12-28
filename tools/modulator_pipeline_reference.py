"""Experimental interpolation-to-ternary reference pipeline.

This connects the exploratory profile-specific FIR interpolator to the
stateful ternary modulator. It still has no reconstruction decoder or BDSN
packing and is not a production encoder.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from fir_design import design_interpolator
from modulator_candidate import (
    BDS4_CANDIDATE, BDS8_CANDIDATE, ModulatorConfig,
    ModulatorResult, TernaryModulator,
)
from polyphase_reference import PolyphaseInterpolator


@dataclass(frozen=True)
class PipelineResult:
    modulator: ModulatorResult
    pcm_frames_processed: int
    symbols_emitted: int


class ReferencePipeline:
    """One-channel stateful FIR + ternary candidate context."""

    def __init__(self, config: ModulatorConfig):
        if config.osr not in (32, 64):
            raise ValueError("unsupported profile OSR")
        candidate = design_interpolator(config.osr)
        self.interpolator = PolyphaseInterpolator(candidate.taps, config.osr)
        self.modulator = TernaryModulator(config)
        self.pcm_frames_processed = 0

    def reset(self) -> None:
        self.interpolator.reset()
        self.modulator.reset()
        self.pcm_frames_processed = 0

    def process(self, pcm_samples: Iterable[float]) -> PipelineResult:
        pcm = tuple(float(x) for x in pcm_samples)
        high_rate = self.interpolator.process(pcm)
        result = self.modulator.process(high_rate)
        self.pcm_frames_processed += len(pcm)
        return PipelineResult(result, self.pcm_frames_processed,
                              len(result.symbols))


def profile_config(name: str) -> ModulatorConfig:
    if name == "BDS4":
        return BDS4_CANDIDATE
    if name == "BDS8":
        return BDS8_CANDIDATE
    raise ValueError("profile must be BDS4 or BDS8")
