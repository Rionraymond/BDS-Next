"""Experimental stereo orchestration for the BDS4/BDS8 reference chain.

Output symbol ordering follows the established BDS1 contract:
frame -> channel (L, R) -> phase. This module is not a production encoder.
"""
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
    """Two independent mono DSP states with deterministic BDS frame ordering."""
    def __init__(self, profile: str):
        self.left = ReferencePipeline(profile_config(profile))
        self.right = ReferencePipeline(profile_config(profile))
        self.osr = self.left.interpolator.osr
        self.frames_processed = 0

    def reset(self) -> None:
        self.left.reset()
        self.right.reset()
        self.frames_processed = 0

    def process(self, left_pcm: Iterable[float], right_pcm: Iterable[float]) -> StereoResult:
        left = tuple(float(value) for value in left_pcm)
        right = tuple(float(value) for value in right_pcm)
        if len(left) != len(right):
            raise ValueError("stereo channels must contain the same frame count")
        left_result = self.left.process(left)
        right_result = self.right.process(right)
        ordered: list[int] = []
        for frame in range(len(left)):
            start = frame * self.osr
            end = start + self.osr
            ordered.extend(left_result.modulator.symbols[start:end])
            ordered.extend(right_result.modulator.symbols[start:end])
        self.frames_processed += len(left)
        return StereoResult(left_result, right_result, tuple(ordered), self.frames_processed)
