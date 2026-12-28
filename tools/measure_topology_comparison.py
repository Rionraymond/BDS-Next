"""Compare first- and second-order feedback candidates through reconstructed PCM."""
from __future__ import annotations
import argparse,json
from measure_end_to_end import run_case
from modulator_candidate import (BDS4_CANDIDATE,BDS8_CANDIDATE,
    BDS4_EF1_CANDIDATE,BDS8_EF1_CANDIDATE)

PROFILES=(( "BDS4",44100,BDS4_CANDIDATE,BDS4_EF1_CANDIDATE),
          ( "BDS8",48000,BDS8_CANDIDATE,BDS8_EF1_CANDIDATE))
AMPLITUDES=(0.0003,0.001,0.003,0.01)
FREQUENCY_FRACTIONS=(0.10,0.30,0.45)

def run_matrix(frames:int=256,warmup:int=256)->dict:
    if frames<256 or frames&(frames-1): raise ValueError("frames must be a power of two >=256")
    cases=[]
    for profile,rate,baseline,first_order in PROFILES:
        for candidate in (baseline,first_order):
            for fraction in FREQUENCY_FRACTIONS:
                bin_number=max(1,round(frames*.5*fraction))
                for amplitude in AMPLITUDES:
                    case=run_case(profile,rate,bin_number,amplitude,frames,warmup,candidate)
                    case["frequency_fraction_of_nyquist"]=fraction
                    case["left_tracking_valid"]=case["left"]["fundamental_peak"]>1e-12
                    case["right_tracking_valid"]=case["right"]["fundamental_peak"]>1e-12
                    cases.append(case)
    return {"status":"experimental_reconstructed_pcm_topology_comparison",
        "warning":"Short coherent diagnostic only; not standardized, phase-aligned certification or production approval.",
        "case_count":len(cases),"profiles":["BDS4","BDS8"],
        "topologies":["existing second-order baseline","experimental first-order error feedback"],
        "amplitudes":list(AMPLITUDES),"frequency_fractions_of_nyquist":list(FREQUENCY_FRACTIONS),
        "cases":cases}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--frames",type=int,default=256)
    p.add_argument("--warmup",type=int,default=256); a=p.parse_args()
    print(json.dumps(run_matrix(a.frames,a.warmup),indent=2,sort_keys=True))
if __name__=="__main__": main()
