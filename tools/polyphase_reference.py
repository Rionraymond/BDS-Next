"""Stateful reference polyphase interpolation for zero-stuffed input streams."""
from __future__ import annotations
import math
from typing import Iterable, Sequence

class PolyphaseInterpolator:
    """Streaming interpolator; emits OSR output samples per input sample.

    The supplied FIR taps are high-rate interpolation taps with sum approximately
    equal to OSR. Output ordering is phase 0..OSR-1 for each input frame.
    Startup history is zero. State is preserved across process() calls.
    """
    def __init__(self, taps: Sequence[float], osr: int):
        if osr not in (32,64):
            raise ValueError("OSR must be 32 or 64")
        if not taps or len(taps)%2==0:
            raise ValueError("FIR taps must be non-empty and odd length")
        if not all(math.isfinite(v) for v in taps):
            raise ValueError("FIR taps must be finite")
        self.osr=osr
        self.taps=tuple(float(v) for v in taps)
        self.phase_taps=tuple(tuple(self.taps[p::osr]) for p in range(osr))
        self.history=[0.0]*(max(len(p) for p in self.phase_taps)-1)
        self.frames_processed=0

    def reset(self) -> None:
        self.history=[0.0]*len(self.history)
        self.frames_processed=0

    def process(self, samples: Iterable[float]) -> list[float]:
        output=[]
        for sample in samples:
            x=float(sample)
            if not math.isfinite(x):
                raise ValueError("input samples must be finite")
            for phase in self.phase_taps:
                acc=0.0
                for q,coefficient in enumerate(phase):
                    if q==0:
                        value=x
                    else:
                        hidx=q-1
                        value=self.history[hidx] if hidx<len(self.history) else 0.0
                    acc+=coefficient*value
                output.append(acc)
            if self.history:
                self.history[1:]=self.history[:-1]
                self.history[0]=x
            self.frames_processed+=1
        return output
