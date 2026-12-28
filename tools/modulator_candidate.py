"""Experimental independent second-order ternary error-feedback candidates.

This is a research model only. Inputs are already at the modulator rate; this
module does not interpolate PCM, pack BDS symbols, or define production DSP.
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
    adaptive_leak: tuple[float, float, float, float] | None = None

# Existing second-order reference baselines. Do not change without qualification.
BDS4_CANDIDATE = ModulatorConfig("BDS4-EF2-A", 32, 2.0, -1.0)
BDS8_CANDIDATE = ModulatorConfig("BDS8-EF2-B", 64, 1.875, -0.875)

# First-order error-feedback comparison. This is exploratory, not a replacement.
BDS4_EF1_CANDIDATE = ModulatorConfig("BDS4-EF1-X", 32, 1.0, 0.0)
BDS8_EF1_CANDIDATE = ModulatorConfig("BDS8-EF1-X", 64, 1.0, 0.0)

# Raw-symbol screening found better BDS8 low-level tracking with a leaky pole at 0.99.
# This remains experimental until reconstructed-PCM and broadband validation pass.
BDS8_EF2_LEAK_099 = ModulatorConfig("BDS8-EF2-B-I1-L0.990", 64, 1.99, -0.99)

# Smoothly use the low-level leaky pole below 0.01 FS and return to the
# original BDS8 baseline feedback by 0.10 FS to reduce transient overload.
BDS8_EF2_ADAPTIVE_LEAK = ModulatorConfig(
    "BDS8-EF2-ADAPT-L0.990-H0.875-A0.010-0.100",
    64, 1.99, -0.99, 16.0, (0.99, 0.875, 0.01, 0.10),
)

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
        n=len(self.symbols)
        return sum(self.symbols)/n if n else 0.0

def _quantize(value: float) -> int:
    if value>0.5: return 1
    if value < -0.5: return -1
    return 0

class TernaryModulator:
    """Stateful per-channel reference context; state persists between chunks."""
    def __init__(self,config:ModulatorConfig):
        if config.osr not in (32,64): raise ValueError("candidate OSR must be 32 or 64")
        if not all(math.isfinite(v) for v in (config.feedback_1,config.feedback_2,config.state_limit)):
            raise ValueError("modulator parameters must be finite")
        if config.state_limit<=0: raise ValueError("state limit must be positive")
        if config.adaptive_leak is not None:
            if len(config.adaptive_leak) != 4 or not all(math.isfinite(v) for v in config.adaptive_leak):
                raise ValueError("adaptive leak parameters must contain four finite values")
            low_r, high_r, low_amp, high_amp = config.adaptive_leak
            if not (0.0 < high_r <= low_r < 1.0 and 0.0 <= low_amp < high_amp):
                raise ValueError("adaptive leak pole/threshold values are invalid")
        self.config=config
        self.s1=self.s2=0.0
        self.peak1=self.peak2=0.0
        self.overloads=self.clipped=0
    def reset(self):
        self.s1=self.s2=0.0
        self.peak1=self.peak2=0.0
        self.overloads=self.clipped=0
    def process(self,samples:Iterable[float])->ModulatorResult:
        symbols=[]; counts={-1:0,0:0,1:0}
        values=tuple(float(raw) for raw in samples)
        if any(not math.isfinite(x) or abs(x)>2.0 for x in values):
            raise ValueError("modulator input must be finite and within [-2, 2]")
        for x in values:
            if abs(x)>0.95: self.clipped+=1
            feedback_1=self.config.feedback_1
            feedback_2=self.config.feedback_2
            if self.config.adaptive_leak is not None:
                low_r, high_r, low_amp, high_amp = self.config.adaptive_leak
                blend = max(0.0, min(1.0, (abs(x) - low_amp) / (high_amp - low_amp)))
                blend = blend * blend * (3.0 - 2.0 * blend)
                pole = low_r + (high_r - low_r) * blend
                feedback_1 = 1.0 + pole
                feedback_2 = -pole
            v=x+feedback_1*self.s1+feedback_2*self.s2
            q=_quantize(v); error=v-q
            self.s2,self.s1=self.s1,error
            self.peak1=max(self.peak1,abs(self.s1)); self.peak2=max(self.peak2,abs(self.s2))
            if max(abs(self.s1),abs(self.s2))>self.config.state_limit: self.overloads+=1
            symbols.append(q); counts[q]+=1
        return ModulatorResult(tuple(symbols),self.peak1,self.peak2,self.overloads,self.clipped,
                               counts[-1],counts[0],counts[1])

def process(samples:Iterable[float],config:ModulatorConfig)->ModulatorResult:
    return TernaryModulator(config).process(samples)

def repeat_pcm(samples:Iterable[float],osr:int)->tuple[float,...]:
    if osr not in (32,64): raise ValueError("OSR must be 32 or 64")
    output=[]
    for sample in samples:
        x=float(sample)
        if not math.isfinite(x) or abs(x)>1.0: raise ValueError("input must be finite and normalized to [-1, 1]")
        output.extend((x,)*osr)
    return tuple(output)
