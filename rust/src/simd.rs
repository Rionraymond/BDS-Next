pub(crate) type DotProduct = fn(&[f64], &[f64]) -> f64;

pub(crate) fn scalar_dot(a: &[f64], b: &[f64]) -> f64 {
    debug_assert_eq!(a.len(), b.len());
    a.iter().zip(b).map(|(left, right)| left * right).sum()
}

pub(crate) fn select_dot_product() -> DotProduct {
    #[cfg(target_arch = "x86_64")]
    {
        if std::is_x86_feature_detected!("avx2") {
            return dot_avx2;
        }
    }
    #[cfg(target_arch = "wasm32")]
    {
        return dot_wasm_simd128;
    }
    scalar_dot
}

#[cfg(target_arch = "x86_64")]
fn dot_avx2(a: &[f64], b: &[f64]) -> f64 {
    debug_assert_eq!(a.len(), b.len());
    // SAFETY: runtime feature detection in select_dot_product guarantees AVX2.
    unsafe { dot_avx2_inner(a, b) }
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2")]
unsafe fn dot_avx2_inner(a: &[f64], b: &[f64]) -> f64 {
    use std::arch::x86_64::{
        __m256d, _mm256_add_pd, _mm256_loadu_pd, _mm256_mul_pd, _mm256_setzero_pd,
        _mm256_storeu_pd,
    };
    debug_assert_eq!(a.len(), b.len());
    let mut accumulator: __m256d = _mm256_setzero_pd();
    let mut index = 0usize;
    while index + 4 <= a.len() {
        // SAFETY: the loop bounds guarantee four readable f64 values in both slices.
        let left = unsafe { _mm256_loadu_pd(a.as_ptr().add(index)) };
        // SAFETY: the loop bounds guarantee four readable f64 values in both slices.
        let right = unsafe { _mm256_loadu_pd(b.as_ptr().add(index)) };
        accumulator = _mm256_add_pd(accumulator, _mm256_mul_pd(left, right));
        index += 4;
    }
    let mut lanes = [0.0_f64; 4];
    // SAFETY: lanes has room for four f64 values.
    unsafe { _mm256_storeu_pd(lanes.as_mut_ptr(), accumulator) };
    let mut sum = ((lanes[0] + lanes[1]) + lanes[2]) + lanes[3];
    while index < a.len() {
        sum += a[index] * b[index];
        index += 1;
    }
    sum
}

#[cfg(target_arch = "wasm32")]
fn dot_wasm_simd128(a: &[f64], b: &[f64]) -> f64 {
    // SAFETY: this function is only selected for wasm32; its target feature is enabled below.
    unsafe { dot_wasm_simd128_inner(a, b) }
}

#[cfg(target_arch = "wasm32")]
#[target_feature(enable = "simd128")]
unsafe fn dot_wasm_simd128_inner(a: &[f64], b: &[f64]) -> f64 {
    use std::arch::wasm32::{f64x2_add, f64x2_mul, f64x2_splat, v128_load, v128_store};
    debug_assert_eq!(a.len(), b.len());
    let mut accumulator = f64x2_splat(0.0);
    let mut index = 0usize;
    while index + 2 <= a.len() {
        // SAFETY: the loop bounds guarantee two readable f64 values in both slices.
        let left = unsafe { v128_load(a.as_ptr().add(index).cast()) };
        // SAFETY: the loop bounds guarantee two readable f64 values in both slices.
        let right = unsafe { v128_load(b.as_ptr().add(index).cast()) };
        accumulator = f64x2_add(accumulator, f64x2_mul(left, right));
        index += 2;
    }
    let mut lanes = [0.0_f64; 2];
    // SAFETY: lanes has room for two f64 values.
    unsafe { v128_store(lanes.as_mut_ptr().cast(), accumulator) };
    let mut sum = lanes[0] + lanes[1];
    while index < a.len() {
        sum += a[index] * b[index];
        index += 1;
    }
    sum
}

#[cfg(test)]
mod tests {
    use super::{scalar_dot, select_dot_product};

    #[test]
    fn selected_dot_product_matches_scalar_reference_for_fir_lengths() {
        let dot = select_dot_product();
        for length in [1usize, 2, 3, 4, 5, 31, 64, 101, 102, 103, 1728, 3264, 6529] {
            let left: Vec<f64> = (0..length)
                .map(|index| ((index * 37 % 101) as f64 - 50.0) / 53.0)
                .collect();
            let right: Vec<f64> = (0..length)
                .map(|index| ((index * 19 % 97) as f64 - 48.0) / 61.0)
                .collect();
            let expected = scalar_dot(&left, &right);
            let actual = dot(&left, &right);
            assert!((actual - expected).abs() <= 2e-12 * expected.abs().max(1.0),
                "length={length}, actual={actual:e}, expected={expected:e}");
        }
    }
}
