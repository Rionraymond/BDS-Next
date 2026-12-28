import math
import unittest
from fir_design import design_interpolator

class FirDesignTests(unittest.TestCase):
    def test_both_profiles_have_symmetric_finite_dc_normalized_taps(self):
        for osr in (32,64):
            c=design_interpolator(osr)
            self.assertEqual(len(c.taps)%2,1)
            self.assertTrue(all(math.isfinite(x) for x in c.taps))
            self.assertAlmostEqual(c.dc_gain,osr,places=9)
            self.assertLess(c.symmetry_error,1e-14)
            self.assertAlmostEqual(c.group_delay_output_samples,(len(c.taps)-1)/2)
    def test_response_meets_requested_stopband_floor(self):
        for osr in (32,64):
            c=design_interpolator(osr,attenuation_db=60)
            self.assertGreaterEqual(c.stopband_attenuation_db,55)
            self.assertLess(c.passband_ripple_db,0.1)
    def test_default_candidate_meets_dense_80db_response_check(self):
        for osr in (32,64):
            c=design_interpolator(osr)
            self.assertGreaterEqual(c.stopband_attenuation_db,79.5)
            self.assertLess(c.passband_ripple_db,0.01)
    def test_20khz_is_inside_passband_for_44100_hz_input(self):
        import cmath
        for osr in (32,64):
            c=design_interpolator(osr)
            self.assertGreaterEqual(c.passband_edge_input_nyquist, 20000/(44100/2))
            omega=2*math.pi*20000/(osr*44100)
            response=sum(v*cmath.exp(-1j*omega*n) for n,v in enumerate(c.taps))/osr
            level_db=20*math.log10(abs(response))
            self.assertGreater(level_db,-0.01)
            self.assertLess(level_db,0.01)
    def test_rejects_invalid_design_parameters(self):
        for args in ((16,), (32,20), (32,80,0.9,0.8), (32,80,0,1.1)):
            with self.assertRaises(ValueError): design_interpolator(*args)

if __name__=="__main__": unittest.main()
