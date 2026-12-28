"""Combined regression coverage for the six-stage experimental validation campaign."""
import unittest
from end_to_end_reference import StereoEndToEndReference
from measure_transient_response import chirp,measure_impulse,measure_chirp,run_matrix
from measure_long_run_stability import run_profile
from benchmark_reference import run_benchmark,synthetic_program
from source_compatibility import dsd_to_pcm_rate,required_profile,validate_pcm_precision,validate_profile_rate
from modulator_candidate import BDS4_CANDIDATE,BDS8_CANDIDATE,BDS8_EF2_LEAK_099
from modulator_pipeline_reference import ReferencePipeline,profile_config
class ValidationCampaignTests(unittest.TestCase):
    def test_transient_impulse_and_chirp(self):
        for p,r,candidate in (("BDS4",44100,None),("BDS8",48000,None),
                              ("BDS8",48000,BDS8_EF2_LEAK_099)):
            a=measure_impulse(p,r); self.assertTrue(a["all_finite"]); self.assertGreater(a["tail_samples"],0); self.assertGreater(a["peak"],0)
            b=measure_chirp(p,r,256,candidate); self.assertTrue(b["all_finite"]); self.assertEqual(b["left_output_frames_including_tail"],b["right_output_frames_including_tail"])
            self.assertEqual(b["overload_count_left"],0); self.assertEqual(b["overload_count_right"],0)
    def test_transient_cli_matrix_runs_each_candidate(self):
        result = run_matrix()
        self.assertEqual(result["case_count"], 3)
        candidates = [case["chirp"]["candidate"] for case in result["cases"]]
        self.assertEqual(candidates, ["profile-default", "profile-default", "BDS8-EF2-B-I1-L0.990"])
        for case in result["cases"]:
            self.assertTrue(case["chirp"]["all_finite"])
            self.assertEqual(case["chirp"]["overload_count_left"], 0)
            self.assertEqual(case["chirp"]["overload_count_right"], 0)

    def test_coordinated_flush_matches_explicit_zero_extension(self):
        x=chirp(96,48000,.08); y=tuple(.7*v for v in x)
        a=StereoEndToEndReference("BDS8",48000); first=a.process(x,y); tail=a.flush()
        b=StereoEndToEndReference("BDS8",48000); n=b.encoder.left.interpolator.history_len()
        extended=b.process(x+(0.,)*n,y+(0.,)*n)
        ext_left_tail=b.left_reconstructor.flush().samples
        ext_right_tail=b.right_reconstructor.flush().samples
        self.assertEqual(first.left_pcm+tail.left_pcm,extended.left_pcm+ext_left_tail)
        self.assertEqual(first.right_pcm+tail.right_pcm,extended.right_pcm+ext_right_tail)
        self.assertEqual(a.flush().left_pcm,())
        with self.assertRaises(RuntimeError): a.process((0.,),(0.,))
        a.reset(); self.assertEqual(len(a.process((0.,),(0.,)).left_pcm),1)
    def test_chunked_stream_matches_contiguous_with_tail(self):
        x=chirp(192,44100,.09); y=tuple(.83*v for v in x)
        a=StereoEndToEndReference("BDS4",44100); one=a.process(x,y); one_tail=a.flush()
        b=StereoEndToEndReference("BDS4",44100); l=[]; r=[]
        for s,e in ((0,1),(1,18),(18,79),(79,80),(80,192)):
            q=b.process(x[s:e],y[s:e]); l.extend(q.left_pcm); r.extend(q.right_pcm)
        tail=b.flush()
        self.assertEqual(tuple(l),one.left_pcm); self.assertEqual(tuple(r),one.right_pcm)
        self.assertEqual(tuple(l)+tail.left_pcm,one.left_pcm+one_tail.left_pcm)
        self.assertEqual(tuple(r)+tail.right_pcm,one.right_pcm+one_tail.right_pcm)
    def test_long_record_stability(self):
        for c in (BDS4_CANDIDATE,BDS8_CANDIDATE,BDS8_EF2_LEAK_099):
            x=run_profile(c,16384); self.assertEqual(x["symbols"],16384)
            self.assertTrue(x["states_finite"]); self.assertTrue(x["within_state_limit"])
            self.assertEqual(x["overload_count"],0); self.assertEqual(x["clipped_input_count"],0)
    def test_pcm_and_dsd_compatibility(self):
        for r in (44100,48000,96000):
            validate_profile_rate(32,r); ReferencePipeline(profile_config("BDS4"),r)
        for r in (8000,22050,32000,44100,48000,96000,192000,384000,768000,1536000):
            validate_profile_rate(64,r)
        for r in (8000,32000,96001,192000):
            with self.assertRaises(ValueError): validate_profile_rate(32,r)
        self.assertEqual(required_profile(44100),"BDS4"); self.assertEqual(required_profile(32000),"BDS8")
        self.assertEqual(required_profile(192000,"dsd"),"BDS8")
        for src,out in ((2822400,192000),(5644800,384000),(11289600,768000),(22579200,1536000)):
            self.assertEqual(dsd_to_pcm_rate(src),out); self.assertEqual(src*10//147,out)
        for bits in (16,24): validate_pcm_precision(bits)
        for bits in (8,20,32):
            with self.assertRaises(ValueError): validate_pcm_precision(bits)
        with self.assertRaises(ValueError): dsd_to_pcm_rate(2822401)
    def test_python_reference_benchmark(self):
        l,r=synthetic_program(256,44100); self.assertEqual(len(l),len(r))
        for p,rate in (("BDS4",44100),("BDS8",48000)):
            x=run_benchmark(p,rate,256,64); self.assertTrue(x["output_finite"])
            self.assertGreater(x["elapsed_seconds"],0); self.assertGreater(x["python_peak_traced_memory_bytes"],0)
            self.assertEqual(x["overload_count_left"],0); self.assertEqual(x["overload_count_right"],0)
    def test_bad_chirp_inputs(self):
        with self.assertRaises(ValueError): chirp(16,48000)
        with self.assertRaises(ValueError): chirp(256,0)
if __name__=="__main__": unittest.main()
