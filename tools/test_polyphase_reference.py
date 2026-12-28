import math
import unittest
from polyphase_reference import PolyphaseInterpolator

def direct_upsample_filter(x,taps,osr):
    z=[0.0]*(len(x)*osr)
    for i,v in enumerate(x): z[i*osr]=v
    y=[]
    for n in range(len(z)):
        y.append(sum(taps[k]*z[n-k] for k in range(min(n,len(taps)-1)+1)))
    return y

class PolyphaseTests(unittest.TestCase):
    def test_matches_direct_zero_stuff_convolution(self):
        osr=32
        taps=tuple(math.sin(math.pi*(i+1)/10)/(i+1) for i in range(31))
        x=(.25,-.5,.75,0.125)
        interp=PolyphaseInterpolator(taps,osr)
        got=interp.process(x)
        expected=direct_upsample_filter(x,taps,osr)
        self.assertEqual(len(got),len(x)*osr)
        for a,b in zip(got,expected): self.assertAlmostEqual(a,b,places=14)
    def test_chunk_boundaries_preserve_exact_state(self):
        osr=64
        taps=tuple(math.cos(i*.17)/(i+1) for i in range(65))
        x=tuple(math.sin(i*.13)*.7 for i in range(97))
        whole=PolyphaseInterpolator(taps,osr).process(x)
        chunked=PolyphaseInterpolator(taps,osr)
        parts=chunked.process(x[:1])+chunked.process(x[1:18])+chunked.process(x[18:63])+chunked.process(x[63:])
        self.assertEqual(len(whole),len(parts))
        for a,b in zip(whole,parts): self.assertAlmostEqual(a,b,places=15)
    def test_impulse_response_phase_order_and_alignment(self):
        osr=32
        taps=tuple((i+1)/1000 for i in range(33))
        p=PolyphaseInterpolator(taps,osr)
        got=p.process((1.0,0.0))
        expected=direct_upsample_filter((1.0,0.0),taps,osr)
        self.assertEqual(got,expected)
        self.assertEqual(got[:osr],tuple(list(taps[:osr])))
    def test_constant_input_converges_to_each_phase_dc_sum(self):
        for osr in (32,64):
            taps=tuple(math.sin(math.pi*(i+1)/10)/(i+1) for i in range(4*osr+1))
            p=PolyphaseInterpolator(taps,osr)
            p.process((1.0,)*100)
            phases=p.process((1.0,))
            expected=[sum(taps[k::osr]) for k in range(osr)]
            for actual,target in zip(phases,expected):
                self.assertAlmostEqual(actual,target,places=14)
    def test_frames_processed_tracks_stream_across_chunks(self):
        p=PolyphaseInterpolator((.25,.5,.25),32)
        p.process((1.0,2.0))
        p.process((3.0,))
        self.assertEqual(p.frames_processed,3)
    def test_reset_reproduces_initial_stream(self):
        taps=(.1,.2,.4,.2,.1)
        p=PolyphaseInterpolator(taps,32)
        first=p.process((1.0,0.0))
        p.reset()
        self.assertEqual(first,p.process((1.0,0.0)))
    def test_rejects_nonfinite_input_and_invalid_taps(self):
        with self.assertRaises(ValueError): PolyphaseInterpolator((1.0,math.nan,1.0),32)
        p=PolyphaseInterpolator((.25,.5,.25),32)
        with self.assertRaises(ValueError): p.process((0.0,math.inf))
    def test_rejects_even_length_or_unsupported_osr(self):
        with self.assertRaises(ValueError): PolyphaseInterpolator((1.0,1.0),32)
        with self.assertRaises(ValueError): PolyphaseInterpolator((1.0,),16)

if __name__=="__main__": unittest.main()
