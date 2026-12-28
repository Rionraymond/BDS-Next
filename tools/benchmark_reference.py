"""Synthetic-program throughput and memory benchmark for Python reference."""
import argparse,json,math,time,tracemalloc
from end_to_end_reference import StereoEndToEndReference
def synthetic_program(frames,rate):
    if frames<256 or rate<=0: raise ValueError("frames must be >=256 and rate positive")
    l=[]; r=[]
    for n in range(frames):
        t=n/rate; env=.55 if n>frames//8 else 0.; impulse=.12 if n==frames//2 else 0.
        l.append(env*(.16*math.sin(2*math.pi*220*t)+.09*math.sin(2*math.pi*997*t)+.04*math.sin(2*math.pi*6000*t))+impulse)
        r.append(env*(.15*math.sin(2*math.pi*223*t+.31)+.08*math.sin(2*math.pi*1201*t+.17)+.035*math.sin(2*math.pi*7000*t))-impulse)
    return tuple(l),tuple(r)
def run_benchmark(profile,rate,frames=512,chunk_frames=128):
    if chunk_frames<=0: raise ValueError("chunk_frames must be positive")
    l,r=synthetic_program(frames,rate); p=StereoEndToEndReference(profile,rate)
    tracemalloc.start(); start=time.perf_counter(); ol=[]; or_= []; symbols=0
    for i in range(0,frames,chunk_frames):
        x=p.process(l[i:i+chunk_frames],r[i:i+chunk_frames]); ol.extend(x.left_pcm); or_.extend(x.right_pcm)
        symbols+=len(x.encoded.interleaved_symbols)
    tail=p.flush(); ol.extend(tail.left_pcm); or_.extend(tail.right_pcm)
    elapsed=time.perf_counter()-start; _,peak=tracemalloc.get_traced_memory(); tracemalloc.stop()
    return {"profile":profile,"sample_rate_hz":rate,"source_frames":frames,"chunk_frames":chunk_frames,
        "elapsed_seconds":elapsed,"source_frames_per_second":frames/max(elapsed,1e-12),
        "real_time_factor":frames/rate/max(elapsed,1e-12),"ternary_symbols_processed":symbols,
        "output_frames_including_tail":len(ol),"python_peak_traced_memory_bytes":peak,
        "output_finite":all(math.isfinite(v) for v in ol+or_),
        "overload_count_left":p.encoder.left.modulator.overloads,"overload_count_right":p.encoder.right.modulator.overloads}
def main():
    a=argparse.ArgumentParser(); a.add_argument("--frames",type=int,default=512); a.add_argument("--chunk-frames",type=int,default=128); x=a.parse_args()
    if x.frames<256: a.error("--frames must be >=256")
    cases=[run_benchmark("BDS4",44100,x.frames,x.chunk_frames),run_benchmark("BDS8",48000,x.frames,x.chunk_frames)]
    print(json.dumps({"status":"python_reference_benchmark","warning":"Synthetic/Python reference only, not Rust/WASM or production throughput.","cases":cases},indent=2))
if __name__=="__main__": main()
