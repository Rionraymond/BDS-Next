use wide::f64x4;

pub(crate) fn dot_product_ordered(left: &[f64], right: &[f64]) -> f64 {
    debug_assert_eq!(left.len(), right.len());
    let vector_len = left.len() / 4 * 4;
    let mut sum = 0.0;
    for index in (0..vector_len).step_by(4) {
        let a = f64x4::from([
            left[index], left[index + 1], left[index + 2], left[index + 3],
        ]);
        let b = f64x4::from([
            right[index], right[index + 1], right[index + 2], right[index + 3],
        ]);
        let products: [f64; 4] = (a * b).into();
        // Preserve the scalar encoder's exact left-to-right accumulation order.
        sum += products[0];
        sum += products[1];
        sum += products[2];
        sum += products[3];
    }
    for index in vector_len..left.len() {
        sum += left[index] * right[index];
    }
    sum
}

pub(crate) fn dot_product(left: &[f64], right: &[f64]) -> f64 {
    debug_assert_eq!(left.len(), right.len());
    let vector_len = left.len() / 4 * 4;
    let mut accumulator = f64x4::splat(0.0);
    for index in (0..vector_len).step_by(4) {
        let a = f64x4::from([
            left[index], left[index + 1], left[index + 2], left[index + 3],
        ]);
        let b = f64x4::from([
            right[index], right[index + 1], right[index + 2], right[index + 3],
        ]);
        accumulator += a * b;
    }
    let lanes: [f64; 4] = accumulator.into();
    let mut sum = ((lanes[0] + lanes[1]) + lanes[2]) + lanes[3];
    for index in vector_len..left.len() {
        sum += left[index] * right[index];
    }
    sum
}

#[cfg(test)]
mod tests {
    use super::dot_product;

    fn scalar_dot(left: &[f64], right: &[f64]) -> f64 {
        left.iter().zip(right).map(|(a, b)| a * b).sum()
    }

    #[test]
    fn ordered_vector_dot_is_bit_exact_to_scalar_accumulation() {
        for length in [1usize, 2, 3, 4, 5, 31, 64, 101, 102, 103, 1728, 3264, 6529] {
            let left: Vec<f64> = (0..length)
                .map(|index| ((index * 37 % 101) as f64 - 50.0) / 53.0)
                .collect();
            let right: Vec<f64> = (0..length)
                .map(|index| ((index * 19 % 97) as f64 - 48.0) / 61.0)
                .collect();
            let mut expected = 0.0;
            for (&a, &b) in left.iter().zip(&right) {
                expected += a * b;
            }
            assert_eq!(super::dot_product_ordered(&left, &right).to_bits(), expected.to_bits());
        }
    }

    #[test]
    fn vector_dot_matches_scalar_reference_for_fir_lengths() {
        for length in [1usize, 2, 3, 4, 5, 31, 64, 101, 102, 103, 1728, 3264, 6529] {
            let left: Vec<f64> = (0..length)
                .map(|index| ((index * 37 % 101) as f64 - 50.0) / 53.0)
                .collect();
            let right: Vec<f64> = (0..length)
                .map(|index| ((index * 19 % 97) as f64 - 48.0) / 61.0)
                .collect();
            let expected = scalar_dot(&left, &right);
            let actual = dot_product(&left, &right);
            assert!((actual - expected).abs() <= 2e-12 * expected.abs().max(1.0),
                "length={length}, actual={actual:e}, expected={expected:e}");
        }
    }
}
