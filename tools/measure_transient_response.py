"""Impulse and chirp diagnostics for the experimental BDS DSP reference."""
import json,math
from reconstruction_reference import TernaryReconstructor
from end_to_end_reference import StereoEndToEndReference
from modulator_candidate import BDS8_EF2_LEAK_099
def chirp(frames:int,sample_rate:int,amplitude:float=.12):
    if frames<32 or sample_rate<=0 or not 0<amplitude<=.9: raise ValueError("invalid chirp parameters")
    phase=0.; out=[]
    for i in range(frames):
        hz=40.+(sample_rate*.44-40.)*i/max(1,frames-1)
        out.append(amplitude*math.sin(phase)); phase+=2*math.pi*hz/sample_rate
    return tuple(out)
def measure_impulse(profile,rate):
    osr=32 if profile=="BDS4" else 64; r=TernaryReconstructor(osr,rate)
    symbols=[0]*(len(r.taps)+4*osr); symbols[r.decimation_phase]=1
    body=r.process(symbols).samples; tail=r.flush().samples; y=body+tail
    peak=max(range(len(y)),key=lambda i:abs(y[i]))
    return {"profile":profile,"rate_hz":rate,"fir_taps":len(r.taps),"output_samples":len(y),
        "peak":y[peak],"peak_index":peak,"rms":math.sqrt(sum(v*v for v in y)/len(y)),
        "all_finite":all(math.isfinite(v) for v in y),"tail_samples":len(tail)}
def measure_chirp(profile,rate,frames=512,config_override=None):
    x=chirp(frames,rate); p=StereoEndToEndReference(profile,rate,config_override=config_override)
    result=p.process(x,tuple(.8*v for v in x)); tail=p.flush()
    l=result.left_pcm+tail.left_pcm; r=result.right_pcm+tail.right_pcm
    return {"profile":profile,"candidate":config_override.name if config_override else "profile-default",
        "rate_hz":rate,"source_frames":frames,
        "left_output_frames_including_tail":len(l),"right_output_frames_including_tail":len(r),
        "left_peak":max(abs(v) for v in l),"right_peak":max(abs(v) for v in r),
        "all_finite":all(math.isfinite(v) for v in l+r),
        "overload_count_left":result.encoded.left.modulator.overload_count,
        "overload_count_right":result.encoded.right.modulator.overload_count,
        "interpolation_drain_frames":tail.interpolation_drain_frames,
        "reconstruction_tail_frames":tail.reconstruction_tail_frames}
def run_matrix():
    cases = [
        {
            "impulse": measure_impulse(profile, rate),
            "chirp": measure_chirp(profile, rate, config_override=candidate),
        }
        for profile, rate, candidate in (
            ("BDS4", 44_100, None),
            ("BDS8", 48_000, None),
            ("BDS8", 48_000, BDS8_EF2_LEAK_099),
        )
    ]
    return {
        "status": "experimental_transient_diagnostics",
        "warning": "Not standardized transient/audio-quality certification.",
        "case_count": len(cases),
        "cases": cases,
    }


def main():
    print(json.dumps(run_matrix(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
