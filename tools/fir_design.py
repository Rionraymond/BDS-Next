"""Exploratory Kaiser-windowed sinc interpolator design; no coefficients are frozen."""
from __future__ import annotations
import math
from dataclasses import dataclass

@dataclass(frozen=True)
class FirCandidate:
    osr: int
    attenuation_target_db: float
    passband_edge_input_nyquist: float
    stopband_edge_input_nyquist: float
    taps: tuple[float,...]
    estimated_attenuation_db: float
    passband_ripple_db: float
    stopband_attenuation_db: float
    dc_gain: float
    symmetry_error: float
    group_delay_output_samples: float

def _i0(x: float) -> float:
    total=term=1.0
    y=x*x/4.0
    for k in range(1,256):
        term*=y/(k*k); total+=term
        if term<=total*1e-16: break
    return total

def _kaiser_beta(a: float) -> float:
    if a>50: return 0.1102*(a-8.7)
    if a>=21: return 0.5842*(a-21)**0.4+0.07886*(a-21)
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
        half=size//2; root=complex(math.cos(-2*math.pi/size),math.sin(-2*math.pi/size))
        for start in range(0,n,size):
            w=1+0j
            for off in range(half):
                a=values[start+off]; b=w*values[start+off+half]
                values[start+off]=a+b; values[start+off+half]=a-b; w*=root
        size*=2
    return values

def design_interpolator(osr: int, attenuation_db: float=80.0,
                        passband_edge_input_nyquist: float=0.95,
                        stopband_edge_input_nyquist: float=1.05) -> FirCandidate:
    """Design a linear-phase interpolation prototype with DC gain=OSR.

    Edge parameters are fractions of the original input Nyquist frequency.
    They are intentionally explicit and exploratory; the application-specific
    passband/transition requirements must be agreed before freezing any filter.
    """
    if osr not in (32,64): raise ValueError("OSR must be 32 or 64")
    if not math.isfinite(attenuation_db) or not 21<=attenuation_db<=140:
        raise ValueError("attenuation target must be finite and in [21, 140] dB")
    if not (0<passband_edge_input_nyquist<stopband_edge_input_nyquist<2):
        raise ValueError("edges must satisfy 0 < passband < stopband < 2")
    fp=passband_edge_input_nyquist/(2*osr)
    fs=stopband_edge_input_nyquist/(2*osr)
    width=fs-fp
    dw=2*math.pi*width
    order=math.ceil((attenuation_db-8)/(2.285*dw))
    if order%2: order+=1
    count=order+1
    mid=order/2
    beta=_kaiser_beta(attenuation_db)
    denom=_i0(beta)
    raw=[]
    for n in range(count):
        m=n-mid
        cutoff=(fp+fs)/2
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
    pass_bins=[abs(response[k])/osr for k in range(half+1)
               if k/fft_size<=fp]
    stop_bins=[abs(response[k])/osr for k in range(half+1)
               if k/fft_size>=fs]
    ripple=max(abs(20*math.log10(max(v,1e-300))) for v in pass_bins)
    stop=max(stop_bins,default=0.0)
    stop_db=-20*math.log10(max(stop,1e-300))
    return FirCandidate(osr,attenuation_db,passband_edge_input_nyquist,
        stopband_edge_input_nyquist,taps,attenuation_db,ripple,stop_db,
        sum(taps),sym,order/2)

if __name__=="__main__":
    for factor in (32,64):
        c=design_interpolator(factor)
        print(f"OSR={factor} taps={len(c.taps)} delay={c.group_delay_output_samples:.1f} "
              f"passband_ripple={c.passband_ripple_db:.6f} dB "
              f"stopband_attenuation={c.stopband_attenuation_db:.2f} dB "
              f"DC_gain={c.dc_gain:.12f} symmetry_error={c.symmetry_error:.3e}")
