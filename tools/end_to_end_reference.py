"""Experimental full stereo BDS DSP reference: interpolation, modulation, reconstruction."""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Iterable
from reconstruction_reference import TernaryReconstructor
from stereo_pipeline_reference import StereoReferencePipeline, StereoResult

@dataclass(frozen=True)
class EndToEndResult:
    encoded: StereoResult
    left_pcm: tuple[float, ...]
    right_pcm: tuple[float, ...]
    input_frames_processed: int

class StereoEndToEndReference:
    """Stateful experimental stereo reference chain; not a production codec."""
    def __init__(self, profile: str, input_sample_rate: int = 48000,
                 source_cutoff_hz: float | None = None,
                 transition_hz: float | None = None):
        self.encoder = StereoReferencePipeline(profile, input_sample_rate,
                                               source_cutoff_hz, transition_hz)
        osr = self.encoder.osr
        self.left_reconstructor = TernaryReconstructor(
            osr, input_sample_rate, source_cutoff_hz, transition_hz)
        self.right_reconstructor = TernaryReconstructor(
            osr, input_sample_rate, source_cutoff_hz, transition_hz)
        interpolation_delay = (
            self.encoder.left.filter_candidate.group_delay_output_samples / osr)
        reconstruction_delay = self.left_reconstructor.group_delay_input_samples
        self.interpolation_delay_input_samples = interpolation_delay
        self.reconstruction_delay_input_samples = reconstruction_delay
        self.filter_delay_input_samples = interpolation_delay + reconstruction_delay
        self.integer_delay_input_samples = math.floor(self.filter_delay_input_samples)
        self.fractional_delay_input_samples = (
            self.filter_delay_input_samples - self.integer_delay_input_samples)
        self.input_frames_processed = 0

    def reset(self) -> None:
        self.encoder.reset()
        self.left_reconstructor.reset()
        self.right_reconstructor.reset()
        self.input_frames_processed = 0

    def process(self, left_pcm: Iterable[float],
                right_pcm: Iterable[float]) -> EndToEndResult:
        left_input = tuple(float(value) for value in left_pcm)
        right_input = tuple(float(value) for value in right_pcm)
        if len(left_input) != len(right_input):
            raise ValueError("stereo channels must contain the same frame count")
        chunk_frames = len(left_input)
        encoded = self.encoder.process(left_input, right_input)
        left = self.left_reconstructor.process(
            encoded.left.modulator.symbols).samples
        right = self.right_reconstructor.process(
            encoded.right.modulator.symbols).samples
        if len(left) != len(right):
            raise RuntimeError("reconstructed stereo channel lengths diverged")
        self.input_frames_processed += chunk_frames
        if len(left) != chunk_frames:
            raise RuntimeError("reconstruction output frame count mismatch")
        if not all(math.isfinite(x) for x in left + right):
            raise RuntimeError("non-finite reconstruction output")
        return EndToEndResult(encoded, left, right, self.input_frames_processed)
