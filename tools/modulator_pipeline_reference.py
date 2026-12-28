"""Experimental interpolation-to-ternary reference pipeline."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable
from fir_design import design_interpolator_for_rate
from modulator_candidate import (BDS4_CANDIDATE, BDS8_CANDIDATE,
    ModulatorConfig, ModulatorResult, TernaryModulator)
from polyphase_reference import PolyphaseInterpolator
from source_compatibility import validate_profile_rate

@dataclass(frozen=True)
class PipelineResult:
    modulator: ModulatorResult
    pcm_frames_processed: int
    symbols_emitted: int

class ReferencePipeline:
    """One-channel stateful source-bandwidth-aware FIR + ternary candidate."""
    def __init__(self, config: ModulatorConfig, input_sample_rate: int = 48000,
                 source_cutoff_hz: float | None = None,
                 transition_hz: float | None = None):
        if config.osr not in (32,64):
            raise ValueError("unsupported profile OSR")
        validate_profile_rate(config.osr, input_sample_rate)
        self.input_sample_rate=input_sample_rate
        self.source_cutoff_hz=(input_sample_rate/2 if source_cutoff_hz is None
                               else float(source_cutoff_hz))
        candidate=design_interpolator_for_rate(config.osr,input_sample_rate,
            source_cutoff_hz,transition_hz)
        self.interpolator=PolyphaseInterpolator(candidate.taps,config.osr)
        self.modulator=TernaryModulator(config)
        self.pcm_frames_processed=0
        self.filter_candidate=candidate

    def reset(self) -> None:
        self.interpolator.reset(); self.modulator.reset()
        self.pcm_frames_processed=0

    def process(self, pcm_samples: Iterable[float]) -> PipelineResult:
        pcm=tuple(float(x) for x in pcm_samples)
        high_rate=self.interpolator.process(pcm)
        result=self.modulator.process(high_rate)
        self.pcm_frames_processed+=len(pcm)
        return PipelineResult(result,self.pcm_frames_processed,len(result.symbols))

def profile_config(name: str) -> ModulatorConfig:
    if name=="BDS4": return BDS4_CANDIDATE
    if name=="BDS8": return BDS8_CANDIDATE
    raise ValueError("profile must be BDS4 or BDS8")
