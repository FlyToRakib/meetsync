//! Play voices to the virtual microphone and to the user's headphones.

use std::io::{self, Read};
use std::sync::atomic::{AtomicBool, AtomicU8, Ordering};
use std::sync::{Arc, Mutex};

use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
use cpal::{Error, ErrorKind, FromSample, SampleFormat, SizedSample, Stream};
use rtrb::{Consumer, Producer, RingBuffer};

use crate::protocol::Mode;
use crate::resample::Resampler;

/// More than the longest sentence.
const SPEECH_SECONDS: u32 = 60;
/// Real voice waits this long before it starts, so that small delays are not heard.
const REAL_VOICE_START_MS: u32 = 30;
/// More waiting sound than this is dropped, so that the delay cannot grow.
const REAL_VOICE_LONGEST_MS: u32 = 120;

#[derive(Clone)]
pub struct Switch(Arc<AtomicU8>);

impl Switch {
    pub fn new(mode: Mode) -> Self {
        Self(Arc::new(AtomicU8::new(mode as u8)))
    }

    pub fn set(&self, mode: Mode) {
        self.0.store(mode as u8, Ordering::Relaxed);
    }

    fn is(&self, mode: Mode) -> bool {
        self.0.load(Ordering::Relaxed) == mode as u8
    }
}

/// One writable end of a ring. Only worker threads lock it, never the audio thread.
#[derive(Clone)]
pub struct Queue {
    samples: Arc<Mutex<Producer<f32>>>,
    pub rate: u32,
}

impl Queue {
    fn new(rate: u32, length: u32) -> (Self, Consumer<f32>) {
        let (producer, consumer) = RingBuffer::new(length as usize);
        let samples = Arc::new(Mutex::new(producer));
        (Self { samples, rate }, consumer)
    }

    pub fn push(&self, samples: &[f32]) {
        let Ok(mut producer) = self.samples.lock() else {
            return;
        };
        for sample in samples {
            if producer.push(*sample).is_err() {
                return;
            }
        }
    }
}

/// An open output device. Dropping it stops the sound.
pub struct Speaker {
    pub speech: Queue,
    pub real_voice: Queue,
    switch: Switch,
    speaking: Arc<AtomicBool>,
    _stream: Stream,
}

/// Decides each sample on the audio thread: no locks, no allocation.
struct Mixer {
    speech: Consumer<f32>,
    real_voice: Consumer<f32>,
    switch: Switch,
    speaking: Arc<AtomicBool>,
    /// Waiting samples needed before the real voice starts, and the most that may wait.
    start: usize,
    longest: usize,
    flowing: bool,
}

impl Mixer {
    fn begin(&mut self) {
        if !self.switch.is(Mode::Ai) {
            while self.speech.pop().is_ok() {}
        }
        let keep = if self.switch.is(Mode::Real) {
            self.longest
        } else {
            0
        };
        if self.real_voice.slots() > keep {
            // Keep only the newest part.
            let target = keep.min(self.start);
            while self.real_voice.slots() > target && self.real_voice.pop().is_ok() {}
        }
        self.speaking
            .store(self.speech.slots() > 0, Ordering::Relaxed);
    }

    fn next(&mut self) -> f32 {
        if self.switch.is(Mode::Real) {
            if !self.flowing && self.real_voice.slots() < self.start {
                return 0.0;
            }
            let sample = self.real_voice.pop();
            self.flowing = sample.is_ok();
            return sample.unwrap_or(0.0);
        }
        self.flowing = false;
        self.speech.pop().unwrap_or(0.0)
    }
}

fn open<T>(
    device: &cpal::Device,
    config: cpal::StreamConfig,
    mut mixer: Mixer,
    on_lost: impl Fn(String) + Send + 'static,
) -> Result<Stream, Error>
where
    T: SizedSample + FromSample<f32>,
{
    let channels = usize::from(config.channels).max(1);
    device.build_output_stream(
        config,
        move |output: &mut [T], _: &_| {
            mixer.begin();
            for frame in output.chunks_mut(channels) {
                frame.fill(T::from_sample(mixer.next()));
            }
        },
        move |error: Error| match error.kind() {
            ErrorKind::DeviceChanged | ErrorKind::Xrun | ErrorKind::RealtimeDenied => {}
            _ => on_lost(error.to_string()),
        },
        None,
    )
}

impl Speaker {
    /// Without an id, the system default is used.
    pub fn open(
        id: Option<&str>,
        mode: Mode,
        on_lost: impl Fn(String) + Send + 'static,
    ) -> Result<Self, String> {
        let text = |error: Error| error.to_string();
        let host = cpal::default_host();
        let device = match id {
            Some(id) => id.parse().ok().and_then(|id| host.device_by_id(&id)),
            None => host.default_output_device(),
        }
        .ok_or("device not found")?;
        let supported = device.default_output_config().map_err(text)?;
        let format = supported.sample_format();
        let config: cpal::StreamConfig = supported.into();
        let rate = config.sample_rate;

        let (speech, speech_out) = Queue::new(rate, rate * SPEECH_SECONDS);
        let (real_voice, real_voice_out) = Queue::new(rate, rate);
        let switch = Switch::new(mode);
        let speaking = Arc::new(AtomicBool::new(false));
        let mixer = Mixer {
            speech: speech_out,
            real_voice: real_voice_out,
            switch: switch.clone(),
            speaking: speaking.clone(),
            start: (rate * REAL_VOICE_START_MS / 1000) as usize,
            longest: (rate * REAL_VOICE_LONGEST_MS / 1000) as usize,
            flowing: false,
        };
        let stream = match format {
            SampleFormat::F32 => open::<f32>(&device, config, mixer, on_lost),
            SampleFormat::I16 => open::<i16>(&device, config, mixer, on_lost),
            SampleFormat::I32 => open::<i32>(&device, config, mixer, on_lost),
            other => return Err(format!("unsupported sample format {other}")),
        }
        .map_err(text)?;
        stream.play().map_err(text)?;
        Ok(Self {
            speech,
            real_voice,
            switch,
            speaking,
            _stream: stream,
        })
    }

    pub fn set_mode(&self, mode: Mode) {
        self.switch.set(mode);
    }

    pub fn speaking(&self) -> bool {
        self.speaking.load(Ordering::Relaxed)
    }
}

/// Where voices from the engine go: to the client, and to the user.
#[derive(Clone, Default)]
pub struct Voices {
    pub client: Option<Queue>,
    pub user: Option<Queue>,
}

/// Read finished sentences until the engine closes the connection.
///
/// Each one is `u8` target (0 client, 1 user), `u32` rate, `u32` sample count, then samples.
pub fn receive(mut socket: impl Read, voices: &Voices) -> io::Result<()> {
    loop {
        let mut header = [0; 9];
        socket.read_exact(&mut header)?;
        let number = |at: usize| {
            u32::from_le_bytes([header[at], header[at + 1], header[at + 2], header[at + 3]])
        };
        let (rate, count) = (number(1), number(5));
        if rate == 0 || count > rate.saturating_mul(SPEECH_SECONDS) {
            return Err(io::ErrorKind::InvalidData.into());
        }
        let mut bytes = vec![0; count as usize * 2];
        socket.read_exact(&mut bytes)?;
        let queue = if header[0] == 0 {
            &voices.client
        } else {
            &voices.user
        };
        let Some(queue) = queue else { continue };
        let samples: Vec<f32> = bytes
            .as_chunks::<2>()
            .0
            .iter()
            .map(|pair| f32::from(i16::from_le_bytes(*pair)) / 32768.0)
            .collect();
        let mut output = Vec::new();
        Resampler::new(rate, queue.rate).process(&samples, &mut output);
        queue.push(&output);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn mixer(mode: Mode) -> (Mixer, Queue, Queue, Switch) {
        let (speech, speech_out) = Queue::new(1000, 1000);
        let (real, real_out) = Queue::new(1000, 1000);
        let switch = Switch::new(mode);
        let mixer = Mixer {
            speech: speech_out,
            real_voice: real_out,
            switch: switch.clone(),
            speaking: Arc::default(),
            start: 2,
            longest: 4,
            flowing: false,
        };
        (mixer, speech, real, switch)
    }

    #[test]
    fn switches_between_voices_at_once() {
        let (mut mixer, speech, real, switch) = mixer(Mode::Ai);
        speech.push(&[0.5; 10]);
        real.push(&[0.1; 3]);
        mixer.begin();
        assert!(mixer.speaking.load(Ordering::Relaxed));
        assert_eq!(mixer.next(), 0.5);

        switch.set(Mode::Real);
        real.push(&[0.2; 3]);
        mixer.begin();
        assert_eq!(mixer.next(), 0.2);
        // The unfinished sentence is gone.
        assert!(!mixer.speaking.load(Ordering::Relaxed));

        switch.set(Mode::Muted);
        real.push(&[0.3; 3]);
        speech.push(&[0.5; 3]);
        mixer.begin();
        assert_eq!(mixer.next(), 0.0);
    }

    #[test]
    fn real_voice_never_falls_behind() {
        let (mut mixer, _, real, _) = mixer(Mode::Real);
        real.push(&[0.1; 20]);
        real.push(&[0.9; 2]);
        mixer.begin();
        assert_eq!(mixer.next(), 0.9);
    }

    #[test]
    fn receives_a_sentence_for_the_client() {
        let (queue, mut heard) = Queue::new(24_000, 1000);
        let voices = Voices {
            client: Some(queue),
            user: None,
        };
        let mut data = vec![1];
        data.extend(24_000u32.to_le_bytes());
        data.extend(1u32.to_le_bytes());
        data.extend(5i16.to_le_bytes());
        data.push(0);
        data.extend(24_000u32.to_le_bytes());
        data.extend(2u32.to_le_bytes());
        data.extend(16_384i16.to_le_bytes());
        data.extend((-16_384i16).to_le_bytes());
        assert!(receive(data.as_slice(), &voices).is_err());
        assert_eq!(heard.pop(), Ok(0.5));
        assert_eq!(heard.pop(), Ok(-0.5));
        assert!(heard.pop().is_err());
    }
}
