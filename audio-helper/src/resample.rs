//! Streaming sample-rate conversion with a windowed-sinc filter.

use std::f64::consts::PI;

/// Zero crossings on each side of the filter. More is sharper but slower.
const CROSSINGS: f64 = 16.0;

pub struct Resampler {
    /// One filter for each possible position between two input samples.
    filters: Vec<Vec<f32>>,
    from: usize,
    to: usize,
    history: Vec<f32>,
    /// Next output position in `history`: whole samples, then parts of `to`.
    position: usize,
    phase: usize,
}

fn greatest_common_divisor(a: usize, b: usize) -> usize {
    if b == 0 {
        a
    } else {
        greatest_common_divisor(b, a % b)
    }
}

impl Resampler {
    pub fn new(from: u32, to: u32) -> Self {
        let divisor = greatest_common_divisor(from as usize, to as usize);
        let (from, to) = (from as usize / divisor, to as usize / divisor);
        // When lowering the rate, remove what the new rate cannot represent.
        let cutoff = (to as f64 / from as f64).min(1.0);
        let half = (CROSSINGS / cutoff).ceil() as usize;
        let filters = (0..to)
            .map(|phase| {
                let offset = phase as f64 / to as f64;
                let taps: Vec<f64> = (0..2 * half)
                    .map(|tap| {
                        let distance = tap as f64 + 1.0 - half as f64 - offset;
                        let x = PI * distance * cutoff;
                        let sinc = if x == 0.0 { 1.0 } else { x.sin() / x };
                        let window = (PI * distance / (2.0 * half as f64)).cos();
                        sinc * window * window
                    })
                    .collect();
                let sum: f64 = taps.iter().sum();
                taps.iter().map(|tap| (tap / sum) as f32).collect()
            })
            .collect();
        Self {
            filters,
            from,
            to,
            history: vec![0.0; half - 1],
            position: 0,
            phase: 0,
        }
    }

    pub fn process(&mut self, input: &[f32], output: &mut Vec<f32>) {
        if self.from == self.to {
            output.extend_from_slice(input);
            return;
        }
        self.history.extend_from_slice(input);
        let length = self.filters[0].len();
        while self.position + length <= self.history.len() {
            let samples = &self.history[self.position..self.position + length];
            let filter = &self.filters[self.phase];
            output.push(samples.iter().zip(filter).map(|(s, f)| s * f).sum());
            let next = self.phase + self.from;
            self.position += next / self.to;
            self.phase = next % self.to;
        }
        let used = self.position.min(self.history.len());
        self.history.drain(..used);
        self.position -= used;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tone(rate: u32, frequency: f64) -> Vec<f32> {
        (0..rate)
            .map(|n| (2.0 * PI * frequency * f64::from(n) / f64::from(rate)).sin() as f32)
            .collect()
    }

    fn convert(from: u32, to: u32, input: &[f32]) -> Vec<f32> {
        let mut resampler = Resampler::new(from, to);
        let mut output = Vec::new();
        // Uneven pieces, as audio devices deliver them.
        for piece in input.chunks(441) {
            resampler.process(piece, &mut output);
        }
        output
    }

    #[test]
    fn keeps_speech_unchanged() {
        for (from, to) in [(48_000, 16_000), (44_100, 16_000), (24_000, 48_000)] {
            let output = convert(from, to, &tone(from, 440.0));
            let expected = tone(to, 440.0);
            assert!(output.len() > to as usize - 200, "{from} to {to}");
            for (index, (a, b)) in output.iter().zip(&expected).enumerate().skip(200) {
                assert!((a - b).abs() < 0.01, "{from} to {to} at {index}: {a} {b}");
            }
        }
    }

    #[test]
    fn removes_sound_above_the_new_range() {
        let output = convert(48_000, 16_000, &tone(48_000, 12_000.0));
        assert!(output.iter().skip(200).all(|sample| sample.abs() < 0.01));
    }
}
