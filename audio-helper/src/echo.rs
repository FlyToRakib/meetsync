//! Remove what the loudspeakers play from what the microphone hears.

use std::sync::{Arc, Mutex};

use rtrb::Consumer;
use sonora::config::EchoCanceller;
use sonora::{AudioProcessing, Config, StreamConfig};

use crate::resample::Resampler;

pub const RATE: u32 = 48_000;
/// The canceller works in steps of 10 ms.
const STEP: usize = 480;

/// Everything the user hears, as it is played.
#[derive(Clone)]
pub struct Reference {
    pub samples: Arc<Mutex<Consumer<f32>>>,
    pub rate: u32,
}

impl Reference {
    pub fn new(samples: Consumer<f32>, rate: u32) -> Self {
        Self {
            samples: Arc::new(Mutex::new(samples)),
            rate,
        }
    }
}

pub struct Cleaner {
    processing: AudioProcessing,
    reference: Reference,
    from_reference: Resampler,
    from_microphone: Resampler,
    played: Vec<f32>,
    heard: Vec<f32>,
}

impl Cleaner {
    pub fn new(microphone_rate: u32, reference: Reference) -> Self {
        // What was played before the microphone opened cannot be in its sound.
        if let Ok(mut samples) = reference.samples.lock() {
            while samples.pop().is_ok() {}
        }
        let stream = StreamConfig::new(RATE, 1);
        let config = Config {
            echo_canceller: Some(EchoCanceller::default()),
            ..Config::default()
        };
        Self {
            processing: AudioProcessing::builder()
                .config(config)
                .capture_config(stream)
                .render_config(stream)
                .build(),
            from_reference: Resampler::new(reference.rate, RATE),
            from_microphone: Resampler::new(microphone_rate, RATE),
            reference,
            played: Vec::new(),
            heard: Vec::new(),
        }
    }

    /// Take microphone sound and return it at `RATE` without the echo.
    pub fn process(&mut self, input: &[f32], output: &mut Vec<f32>) {
        let mut played = Vec::new();
        if let Ok(mut samples) = self.reference.samples.lock() {
            while let Ok(sample) = samples.pop() {
                played.push(sample);
            }
        }
        self.from_reference.process(&played, &mut self.played);
        self.from_microphone.process(input, &mut self.heard);

        let mut step = [0.0; STEP];
        let whole = self.played.len() - self.played.len() % STEP;
        for frame in self.played[..whole].as_chunks::<STEP>().0 {
            let _ = self
                .processing
                .process_render_f32(&[frame], &mut [&mut step]);
        }
        self.played.drain(..whole);

        let whole = self.heard.len() - self.heard.len() % STEP;
        for frame in self.heard[..whole].as_chunks::<STEP>().0 {
            // The user's words matter most: if cleaning fails, send them as they were heard.
            match self
                .processing
                .process_capture_f32(&[frame], &mut [&mut step])
            {
                Ok(()) => output.extend_from_slice(&step),
                Err(_) => output.extend_from_slice(frame),
            }
        }
        self.heard.drain(..whole);
    }
}

#[cfg(test)]
mod tests {
    use rtrb::RingBuffer;

    use super::*;

    /// Noise that starts and stops like speech.
    fn voice(seed: u32, seconds: usize) -> Vec<f32> {
        let mut state = seed;
        let mut low = 0.0;
        (0..seconds * RATE as usize)
            .map(|index| {
                state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
                let noise = state as f32 / u32::MAX as f32 - 0.5;
                low += 0.2 * (noise - low);
                let syllable = (index as f32 / RATE as f32 * 11.0 + seed as f32).sin();
                low * syllable.max(0.0)
            })
            .collect()
    }

    fn energy(samples: &[f32]) -> f32 {
        samples.iter().map(|sample| sample * sample).sum::<f32>() / samples.len() as f32
    }

    /// 10 seconds of the client alone, then 5 seconds of the user as well.
    fn call(user: &[f32]) -> Vec<f32> {
        let client = voice(7, 15);
        let (mut playing, played) = RingBuffer::new(RATE as usize);
        let mut cleaner = Cleaner::new(RATE, Reference::new(played, RATE));
        let mut output = Vec::new();
        // The room returns the sound after 40 ms, and once more from a wall.
        let echo = |index: usize| {
            let past = |delay: usize| index.checked_sub(delay).map_or(0.0, |at| client[at]);
            0.5 * past(1920) + 0.2 * past(2600)
        };
        for start in (0..client.len()).step_by(512) {
            let end = (start + 512).min(client.len());
            for sample in &client[start..end] {
                playing.push(*sample).unwrap();
            }
            let heard: Vec<f32> = (start..end).map(|at| echo(at) + user[at]).collect();
            cleaner.process(&heard, &mut output);
        }
        output
    }

    #[test]
    fn removes_the_client_and_keeps_the_user() {
        let second = RATE as usize;
        let silence = vec![0.0; 15 * second];
        let alone = call(&silence);
        let echo = energy(&voice(7, 15)[5 * second..10 * second]) * 0.29;
        let left = energy(&alone[5 * second..10 * second]);
        assert!(left < echo / 100.0, "{left} of {echo}");

        let mut user = silence;
        user[10 * second..].copy_from_slice(&voice(99, 5));
        let both = call(&user);
        let kept = energy(&both[11 * second..14 * second]);
        let said = energy(&user[11 * second..14 * second]);
        assert!(kept > said / 4.0, "{kept} of {said}");
    }
}
