//! Stateful ternary error-feedback modulator primitives.
//!
//! This is a Rust port of the experimental Python reference, not a qualified
//! production encoder. Coefficients and stability limits remain experimental.

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct ModulatorConfig {
    pub name: &'static str,
    pub osr: u16,
    pub feedback_1: f64,
    pub feedback_2: f64,
    pub state_limit: f64,
}

pub const BDS4_EF2_REFERENCE: ModulatorConfig = ModulatorConfig {
    name: "BDS4-EF2-A", osr: 32, feedback_1: 2.0, feedback_2: -1.0, state_limit: 16.0,
};
pub const BDS8_EF2_REFERENCE: ModulatorConfig = ModulatorConfig {
    name: "BDS8-EF2-B", osr: 64, feedback_1: 1.875, feedback_2: -0.875, state_limit: 16.0,
};

#[derive(Debug, Clone, PartialEq)]
pub enum ModulatorError {
    UnsupportedOsr,
    NonFiniteConfiguration,
    InvalidStateLimit,
    InvalidInput,
}
impl std::fmt::Display for ModulatorError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::UnsupportedOsr => write!(f, "OSR must be 32 or 64"),
            Self::NonFiniteConfiguration => write!(f, "modulator coefficients must be finite"),
            Self::InvalidStateLimit => write!(f, "state limit must be finite and positive"),
            Self::InvalidInput => write!(f, "input must be finite and normalized to [-1, 1]"),
        }
    }
}
impl std::error::Error for ModulatorError {}

#[derive(Debug, Clone, Default, PartialEq)]
pub struct ModulatorStats {
    pub symbols_processed: u64,
    pub peak_state_1: f64,
    pub peak_state_2: f64,
    pub overload_count: u64,
    pub clipped_input_count: u64,
    pub symbol_minus: u64,
    pub symbol_zero: u64,
    pub symbol_plus: u64,
}
impl ModulatorStats {
    pub fn symbol_mean(&self) -> f64 {
        if self.symbols_processed == 0 { return 0.0; }
        (self.symbol_plus as f64 - self.symbol_minus as f64) / self.symbols_processed as f64
    }
}

#[derive(Debug, Clone)]
pub struct TernaryModulator {
    config: ModulatorConfig,
    state_1: f64,
    state_2: f64,
    stats: ModulatorStats,
}
impl TernaryModulator {
    pub fn new(config: ModulatorConfig) -> Result<Self, ModulatorError> {
        if !matches!(config.osr, 32 | 64) { return Err(ModulatorError::UnsupportedOsr); }
        if !config.feedback_1.is_finite() || !config.feedback_2.is_finite() {
            return Err(ModulatorError::NonFiniteConfiguration);
        }
        if !config.state_limit.is_finite() || config.state_limit <= 0.0 {
            return Err(ModulatorError::InvalidStateLimit);
        }
        Ok(Self { config, state_1: 0.0, state_2: 0.0, stats: ModulatorStats::default() })
    }

    pub fn reset(&mut self) {
        self.state_1 = 0.0;
        self.state_2 = 0.0;
        self.stats = ModulatorStats::default();
    }

    pub fn stats(&self) -> &ModulatorStats { &self.stats }
    pub fn states(&self) -> (f64, f64) { (self.state_1, self.state_2) }

    /// Process a bounded block while preserving both feedback states across calls.
    pub fn process(&mut self, input: &[f64]) -> Result<Vec<i8>, ModulatorError> {
        // Validate the whole block before changing state: a rejected block must
        // not leave a partially advanced modulator context.
        if input.iter().any(|x| !x.is_finite() || x.abs() > 1.0) {
            return Err(ModulatorError::InvalidInput);
        }
        let mut output = Vec::with_capacity(input.len());
        for &x in input {
            if x.abs() > 0.95 { self.stats.clipped_input_count += 1; }
            let value = x + self.config.feedback_1 * self.state_1
                + self.config.feedback_2 * self.state_2;
            let symbol = if value > 0.5 { 1 } else if value < -0.5 { -1 } else { 0 };
            let error = value - symbol as f64;
            self.state_2 = self.state_1;
            self.state_1 = error;
            self.stats.peak_state_1 = self.stats.peak_state_1.max(self.state_1.abs());
            self.stats.peak_state_2 = self.stats.peak_state_2.max(self.state_2.abs());
            if self.state_1.abs().max(self.state_2.abs()) > self.config.state_limit {
                self.stats.overload_count += 1;
            }
            match symbol { -1 => self.stats.symbol_minus += 1, 0 => self.stats.symbol_zero += 1, 1 => self.stats.symbol_plus += 1, _ => unreachable!() }
            self.stats.symbols_processed += 1;
            output.push(symbol);
        }
        Ok(output)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PackedTernary {
    pub bytes: Vec<u8>,
    pub symbol_count: u64,
    pub padding_symbols: u8,
}

/// Pack five symbols per byte using BDS1's established big-endian radix-3 map.
/// Missing final positions are padded with neutral symbols (0).
pub fn pack_symbols(symbols: &[i8]) -> Result<PackedTernary, ModulatorError> {
    let mut bytes = Vec::with_capacity(symbols.len().div_ceil(5));
    for chunk in symbols.chunks(5) {
        let mut value = 0u16;
        for index in 0..5 {
            let symbol = chunk.get(index).copied().unwrap_or(0);
            let trit = match symbol { -1 => 0, 0 => 1, 1 => 2, _ => return Err(ModulatorError::InvalidInput) };
            value += trit * [81, 27, 9, 3, 1][index];
        }
        bytes.push(value as u8);
    }
    Ok(PackedTernary {
        bytes,
        symbol_count: symbols.len() as u64,
        padding_symbols: ((5 - symbols.len() % 5) % 5) as u8,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn profile_reference_constants_are_distinct() {
        assert_eq!(BDS4_EF2_REFERENCE.osr, 32);
        assert_eq!(BDS8_EF2_REFERENCE.osr, 64);
        assert_ne!(BDS4_EF2_REFERENCE.feedback_1, BDS8_EF2_REFERENCE.feedback_1);
    }

    #[test]
    fn chunked_processing_matches_contiguous_processing() {
        let input: Vec<f64> = (0..4096).map(|i| 0.2 * (i as f64 * 0.013).sin()).collect();
        let mut whole = TernaryModulator::new(BDS4_EF2_REFERENCE).unwrap();
        let expected = whole.process(&input).unwrap();
        let mut chunked = TernaryModulator::new(BDS4_EF2_REFERENCE).unwrap();
        let mut actual = Vec::new();
        for block in input.chunks(137) { actual.extend(chunked.process(block).unwrap()); }
        assert_eq!(actual, expected);
        assert_eq!(chunked.stats(), whole.stats());
        assert_eq!(chunked.states(), whole.states());
    }

    #[test]
    fn packing_uses_radix3_and_neutral_padding() {
        let packed = pack_symbols(&[-1, 0, 1, -1, 0, 1]).unwrap();
        assert_eq!(packed.bytes, vec![46, 202]);
        assert_eq!(packed.symbol_count, 6);
        assert_eq!(packed.padding_symbols, 4);
        assert_eq!(pack_symbols(&[0, 0, 0, 0, 0]).unwrap().bytes, vec![121]);
        assert_eq!(pack_symbols(&[1, 1, 1, 1, 1]).unwrap().bytes, vec![242]);
    }

    #[test]
    fn rejects_invalid_symbols_and_nonfinite_audio() {
        assert_eq!(pack_symbols(&[2]), Err(ModulatorError::InvalidInput));
        let mut modulator = TernaryModulator::new(BDS8_EF2_REFERENCE).unwrap();
        assert_eq!(modulator.process(&[f64::NAN]), Err(ModulatorError::InvalidInput));
        assert_eq!(modulator.process(&[1.01]), Err(ModulatorError::InvalidInput));
    }

    #[test]
    fn invalid_block_does_not_partially_advance_state() {
        let mut modulator = TernaryModulator::new(BDS4_EF2_REFERENCE).unwrap();
        modulator.process(&[0.01, -0.02]).unwrap();
        let before_states = modulator.states();
        let before_stats = modulator.stats().clone();
        assert_eq!(modulator.process(&[0.03, f64::INFINITY]), Err(ModulatorError::InvalidInput));
        assert_eq!(modulator.states(), before_states);
        assert_eq!(modulator.stats(), &before_stats);
    }

    #[test]
    fn reset_restarts_deterministic_state() {
        let input = [0.01, -0.02, 0.03, -0.04];
        let mut modulator = TernaryModulator::new(BDS4_EF2_REFERENCE).unwrap();
        let first = modulator.process(&input).unwrap();
        modulator.reset();
        assert_eq!(modulator.process(&input).unwrap(), first);
    }
}
