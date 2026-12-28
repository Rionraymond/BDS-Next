"""Experimental full stereo BDS DSP reference."""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Iterable
from modulator_candidate import ModulatorConfig
from reconstruction_reference import TernaryReconstructor
from stereo_pipeline_reference import StereoReferencePipeline, StereoResult

@dataclass(frozen=True)
class EndToEndResult:
    encoded:StereoResult
    left_pcm:tuple[float,...]
    right_pcm:tuple[float,...]
    input_frames_processed:int
@dataclass(frozen=True)
class EndToEndFlushResult:
    left_pcm:tuple[float,...]
    right_pcm:tuple[float,...]
    interpolation_drain_frames:int
    reconstruction_tail_frames:int

class StereoEndToEndReference:
    """Stateful experimental stereo chain; not a production codec."""
    def __init__(self,profile:str,input_sample_rate:int=48000,
                 source_cutoff_hz:float|None=None,transition_hz:float|None=None,
                 config_override:ModulatorConfig|None=None):
        self.encoder=StereoReferencePipeline(profile,input_sample_rate,source_cutoff_hz,
                                             transition_hz,config_override)
        osr=self.encoder.osr
        self.left_reconstructor=TernaryReconstructor(osr,input_sample_rate,source_cutoff_hz,transition_hz)
        self.right_reconstructor=TernaryReconstructor(osr,input_sample_rate,source_cutoff_hz,transition_hz)
        self.interpolation_delay_input_samples=self.encoder.left.filter_candidate.group_delay_output_samples/osr
        self.reconstruction_delay_input_samples=self.left_reconstructor.group_delay_input_samples
        self.filter_delay_input_samples=self.interpolation_delay_input_samples+self.reconstruction_delay_input_samples
        self.integer_delay_input_samples=math.floor(self.filter_delay_input_samples)
        self.fractional_delay_input_samples=self.filter_delay_input_samples-self.integer_delay_input_samples
        self.input_frames_processed=0; self._flushed=False
    def reset(self):
        self.encoder.reset(); self.left_reconstructor.reset(); self.right_reconstructor.reset()
        self.input_frames_processed=0; self._flushed=False
    def process(self,left_pcm:Iterable[float],right_pcm:Iterable[float])->EndToEndResult:
        if self._flushed: raise RuntimeError("cannot process after end-to-end flush; reset first")
        left_input=tuple(float(v) for v in left_pcm); right_input=tuple(float(v) for v in right_pcm)
        if len(left_input)!=len(right_input): raise ValueError("stereo channels must contain the same frame count")
        n=len(left_input); encoded=self.encoder.process(left_input,right_input)
        left=self.left_reconstructor.process(encoded.left.modulator.symbols).samples
        right=self.right_reconstructor.process(encoded.right.modulator.symbols).samples
        if len(left)!=len(right): raise RuntimeError("reconstructed stereo channel lengths diverged")
        self.input_frames_processed+=n
        if len(left)!=n: raise RuntimeError("reconstruction output frame count mismatch")
        if not all(math.isfinite(v) for v in left+right): raise RuntimeError("non-finite reconstruction output")
        return EndToEndResult(encoded,left,right,self.input_frames_processed)
    def flush(self)->EndToEndFlushResult:
        """Drain interpolation history, clock its tail through modulation, then drain reconstruction."""
        if self._flushed: return EndToEndFlushResult((),(),0,0)
        drain=len(self.encoder.left.interpolator.history); zeros=(0.0,)*drain
        encoded=self.encoder.process(zeros,zeros)
        left_body=self.left_reconstructor.process(encoded.left.modulator.symbols).samples
        right_body=self.right_reconstructor.process(encoded.right.modulator.symbols).samples
        left_tail=self.left_reconstructor.flush().samples; right_tail=self.right_reconstructor.flush().samples
        if len(left_body)!=len(right_body) or len(left_tail)!=len(right_tail):
            raise RuntimeError("stereo finite-stream tail lengths diverged")
        left=left_body+left_tail; right=right_body+right_tail
        if not all(math.isfinite(v) for v in left+right): raise RuntimeError("non-finite finite-stream tail")
        self._flushed=True
        return EndToEndFlushResult(left,right,drain,len(left_tail))
