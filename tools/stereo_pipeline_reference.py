"""Experimental stereo orchestration for the BDS4/BDS8 reference chain."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable
from modulator_pipeline_reference import PipelineResult, ReferencePipeline, profile_config

@dataclass(frozen=True)
class StereoResult:
    left: PipelineResult
    right: PipelineResult
    interleaved_symbols: tuple[int, ...]
    frames_processed: int

class StereoReferencePipeline:
    """Independent per-channel DSP states with BDS frame/channel/phase order."""
    def __init__(self, profile: str, input_sample_rate: int = 48000,
                 source_cutoff_hz: float | None = None,
                 transition_hz: float | None = None):
        config=profile_config(profile)
        args=(config,input_sample_rate,source_cutoff_hz,transition_hz)
        self.left=ReferencePipeline(*args)
        self.right=ReferencePipeline(*args)
        self.osr=self.left.interpolator.osr
        self.frames_processed=0

    def reset(self) -> None:
        self.left.reset(); self.right.reset(); self.frames_processed=0

    def process(self,left_pcm: Iterable[float],right_pcm: Iterable[float]) -> StereoResult:
        left=tuple(float(v) for v in left_pcm)
        right=tuple(float(v) for v in right_pcm)
        if len(left)!=len(right):
            raise ValueError("stereo channels must contain the same frame count")
        lres=self.left.process(left); rres=self.right.process(right)
        ordered=[]
        for frame in range(len(left)):
            start=frame*self.osr; end=start+self.osr
            ordered.extend(lres.modulator.symbols[start:end])
            ordered.extend(rres.modulator.symbols[start:end])
        self.frames_processed+=len(left)
        return StereoResult(lres,rres,tuple(ordered),self.frames_processed)
