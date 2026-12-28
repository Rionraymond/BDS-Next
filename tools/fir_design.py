"""Exploratory Kaiser-windowed sinc interpolation filter design.

Bandwidth is source-rate aware. No fixed 20 kHz ceiling is imposed: an
explicit source cutoff is honored, otherwise the source Nyquist limit is the
declared upper bandwidth. All frequency edges are converted to fractions of
the input Nyquist before designing the OSR-rate prototype.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from functools import lru_cache

@dataclass(frozen=True)
class FirCandidate:
    osr: int
    attenuation_target_db: float
    passband_edge_input_nyquist: float
    stopband_edge_input_nyquist: float
    taps: tuple[float, ...]
    estimated_attenuation_db: float
    passband_ripple_db: float
    stopband_attenuation_db: float
    dc_gain: float
    symmetry_error: float
    group_delay_output_samples: float
    input_sample_rate: int = 0
    source_cutoff_hz: float = 0.0
    transition_hz: float = 0.0

def _i0(x: float) -> float:
    total = term = 1.0
    y = x*x/4.0
    for k in range(1, 256):
        term *= y/(k*k)
        total += term
        if term <= total*1e-16:
            break
    return total

def _kaiser_beta(a: float) -> float:
    if a > 50: return 0.1102*(a-8.7)
    if a >= 21: return 0.5842*(a-21)**0.4+0.07886*(a-21)
    return 0.0

def _fft(values: list[complex]) -> list[complex]:
    n=len(values); j=0
    for i in range(1,n):
        bit=n>>1
        while j&bit: j^=bit; bit>>=1
        j^=bit
        if i<j: values[i],values[j]=values[j],values[i]
    size=2
    while size<=n:
        half=size//2
        root=complex(math.cos(-2*math.pi/size),math.sin(-2*math.pi/size))
        for start in range(0,n,size):
            w=1+0j
            for off in range(half):
                a=values[start+off]; b=w*values[start+off+half]
                values[start+off]=a+b; values[start+off+half]=a-b; w*=root
        size*=2
    return values

@lru_cache(maxsize=64)
def design_interpolator(osr: int, attenuation_db: float=80.0,
                        passband_edge_input_nyquist: float=1.0,
                        stopband_edge_input_nyquist: float=1.1) -> FirCandidate:
    """Design a linear-phase interpolation prototype with DC gain=OSR."""
    if osr not in (32,64): raise ValueError("OSR must be 32 or 64")
    if not math.isfinite(attenuation_db) or not 21<=attenuation_db<=140:
        raise ValueError("attenuation target must be finite and in [21, 140] dB")
    if not (0<passband_edge_input_nyquist<stopband_edge_input_nyquist<2):
        raise ValueError("edges must satisfy 0 < passband < stopband < 2")
    fp=passband_edge_input_nyquist/(2*osr)
    fs=stopband_edge_input_nyquist/(2*osr)
    dw=2*math.pi*(fs-fp)
    order=math.ceil((attenuation_db-8)/(2.285*dw))
    # Keep the linear-phase group delay on a PCM-frame boundary. This lets
    # the finite-file encoder discard startup latency and append the exact FIR
    # tail without changing the BDS1 frame/channel/phase ordering.
    quantum=2*osr
    order=((order+quantum-1)//quantum)*quantum
    count=order+1; mid=order/2
    beta=_kaiser_beta(attenuation_db); denom=_i0(beta)
    raw=[]
    cutoff=(fp+fs)/2
    for n in range(count):
        m=n-mid
        sinc=2*cutoff if m==0 else math.sin(2*math.pi*cutoff*m)/(math.pi*m)
        r=(n-mid)/mid if mid else 0.0
        window=_i0(beta*math.sqrt(max(0.0,1-r*r)))/denom
        raw.append(sinc*window)
    scale=osr/sum(raw)
    taps=tuple(v*scale for v in raw)
    sym=max(abs(taps[i]-taps[-1-i]) for i in range(count))
    fft_size=1
    while fft_size<16*count: fft_size*=2
    response=_fft([complex(v,0) for v in taps]+[0j]*(fft_size-count))
    half=fft_size//2
    pass_bins=[abs(response[k])/osr for k in range(half+1) if k/fft_size<=fp]
    stop_bins=[abs(response[k])/osr for k in range(half+1) if k/fft_size>=fs]
    ripple=max(abs(20*math.log10(max(v,1e-300))) for v in pass_bins)
    stop=max(stop_bins,default=0.0)
    stop_db=-20*math.log10(max(stop,1e-300))
    return FirCandidate(osr,attenuation_db,passband_edge_input_nyquist,
        stopband_edge_input_nyquist,taps,attenuation_db,ripple,stop_db,
        sum(taps),sym,order/2)

@lru_cache(maxsize=128)
def design_interpolator_for_rate(osr: int, input_sample_rate: int,
                                 source_cutoff_hz: float | None = None,
                                 transition_hz: float | None = None,
                                 attenuation_db: float = 80.0) -> FirCandidate:
    """Design an interpolation anti-imaging FIR for the actual source band.

    A finite filter must transition before the first interpolation image,
    which begins at the source Nyquist boundary. Without a declared cutoff,
    reserve up to 10% of Nyquist for this transition while retaining 20 kHz
    at 44.1 kHz and above whenever the Nyquist margin permits it.
    """
    if not isinstance(input_sample_rate, int) or input_sample_rate <= 0:
        raise ValueError("input sample rate must be a positive integer")
    nyquist = input_sample_rate / 2.0
    if source_cutoff_hz is None:
        if transition_hz is None:
            if input_sample_rate >= 44100:
                transition = min(nyquist * 0.10, nyquist - 20000.0)
            else:
                transition = nyquist * 0.10
        else:
            transition = float(transition_hz)
        cutoff = nyquist - transition
    else:
        cutoff = float(source_cutoff_hz)
        available = nyquist - cutoff
        transition = (min(nyquist * 0.10, available)
                      if transition_hz is None else float(transition_hz))
    if not math.isfinite(cutoff) or not 0 < cutoff < nyquist:
        raise ValueError("source passband cutoff must be below input Nyquist")
    if not math.isfinite(transition) or transition <= 0:
        raise ValueError("transition width must be finite and positive")
    stop = cutoff + transition
    if stop > nyquist + 1e-9:
        raise ValueError("anti-imaging transition must end at or below input Nyquist")
    candidate = design_interpolator(osr, attenuation_db,
                                    cutoff / nyquist, stop / nyquist)
    return FirCandidate(**{**candidate.__dict__,
        "input_sample_rate": input_sample_rate,
        "source_cutoff_hz": cutoff, "transition_hz": transition})

if __name__=="__main__":
    for factor,rate in ((32,44100),(32,96000),(64,48000),(64,192000),(64,384000)):
        c=design_interpolator_for_rate(factor,rate)
        print(f"OSR={factor} rate={rate}Hz source_bandwidth={c.source_cutoff_hz:g}Hz "
              f"transition={c.transition_hz:g}Hz taps={len(c.taps)} "
              f"ripple={c.passband_ripple_db:.6f}dB stop={c.stopband_attenuation_db:.2f}dB")
