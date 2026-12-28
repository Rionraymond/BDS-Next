"""Long-record deterministic modulator state and drift characterization."""
import json,math
from modulator_candidate import BDS4_CANDIDATE,BDS8_CANDIDATE,BDS8_EF2_LEAK_099,TernaryModulator
def run_profile(config,symbols=131072):
    if symbols<4096: raise ValueError("long-run record must contain at least 4096 symbols")
    m=TernaryModulator(config); idle=(0. for _ in range(symbols//4)); n=symbols//2
    composite=(.22*math.sin(2*math.pi*i/997)+.11*math.sin(2*math.pi*i/4093) for i in range(n))
    tailn=symbols-symbols//4-n
    dc=(.015+.03*math.sin(2*math.pi*i/1231) for i in range(tailn)); counts=[0,0,0]
    for segment in (idle,composite,dc):
        x=m.process(segment); counts[0]+=x.symbol_minus; counts[1]+=x.symbol_zero; counts[2]+=x.symbol_plus
    total=sum(counts)
    return {"profile":config.name,"osr":config.osr,"symbols":total,"symbol_mean":(counts[2]-counts[0])/total,
        "minus_count":counts[0],"zero_count":counts[1],"plus_count":counts[2],
        "peak_state_1":m.peak1,"peak_state_2":m.peak2,"overload_count":m.overloads,
        "clipped_input_count":m.clipped,"states_finite":math.isfinite(m.s1) and math.isfinite(m.s2),
        "within_state_limit":max(m.peak1,m.peak2)<=config.state_limit}
def main():
    print(json.dumps({"status":"experimental_long_run_stability","warning":"Finite stress record, not proof of unconditional stability.",
        "cases":[run_profile(c) for c in (BDS4_CANDIDATE,BDS8_CANDIDATE,BDS8_EF2_LEAK_099)]},indent=2))
if __name__=="__main__": main()
