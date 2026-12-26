//! Turn captured sound into 16 kHz frames for the engine, and report levels.

use std::io::{self, Write};
use std::net::{Shutdown, TcpStream};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::mpsc::{Receiver, SyncSender, sync_channel};
use std::thread::{self, JoinHandle};
use std::time::{Duration, Instant};

use rtrb::Consumer;

use crate::echo::{self, Cleaner, Reference};
use crate::input::Source;
use crate::playback::{self, Queue, Voices};
use crate::protocol::Engine;
use crate::resample::Resampler;

pub const RATE: u32 = 16_000;
/// 20 ms.
const FRAME: usize = 320;
const POLL: Duration = Duration::from_millis(10);
/// About ten seconds of sound from both sources.
const QUEUED_FRAMES: usize = 1000;

#[derive(Clone, Copy)]
pub enum Channel {
    Microphone = 0,
    Meeting = 1,
}

/// The highest level since it was last read.
#[derive(Clone, Default)]
pub struct Peak(Arc<AtomicU32>);

impl Peak {
    fn raise(&self, value: f32) {
        // Bits of non-negative floats sort in the same order as the floats.
        self.0.fetch_max(value.to_bits(), Ordering::Relaxed);
    }

    pub fn take(&self) -> f32 {
        f32::from_bits(self.0.swap(0, Ordering::Relaxed)).min(1.0)
    }
}

/// `channel`, start time in milliseconds, then samples. All numbers are little-endian.
pub fn encode(channel: Channel, start_ms: u64, samples: &[f32]) -> Vec<u8> {
    let mut frame = Vec::with_capacity(11 + samples.len() * 2);
    frame.push(channel as u8);
    frame.extend(start_ms.to_le_bytes());
    frame.extend((samples.len() as u16).to_le_bytes());
    for sample in samples {
        let value = (sample.clamp(-1.0, 1.0) * f32::from(i16::MAX)) as i16;
        frame.extend(value.to_le_bytes());
    }
    frame
}

/// Sends frames to the engine from its own thread.
pub struct Sender {
    frames: SyncSender<Vec<u8>>,
}

impl Sender {
    pub fn connect(
        engine: &Engine,
        voices: Voices,
        on_lost: impl Fn(String) + Send + 'static,
    ) -> io::Result<Self> {
        let mut socket = TcpStream::connect(("127.0.0.1", engine.port))?;
        socket.set_nodelay(true)?;
        writeln!(socket, "{}", engine.token)?;
        let incoming = socket.try_clone()?;
        thread::spawn(move || {
            // The sending side reports a lost connection.
            let _ = playback::receive(incoming, &voices);
        });
        let (frames, queue): (_, Receiver<Vec<u8>>) = sync_channel(QUEUED_FRAMES);
        thread::spawn(move || {
            for frame in queue {
                if let Err(error) = socket.write_all(&frame) {
                    on_lost(error.to_string());
                    return;
                }
            }
            // The other thread also holds the socket, so closing it needs to be explicit.
            let _ = socket.shutdown(Shutdown::Both);
        });
        Ok(Self { frames })
    }

    fn handle(&self) -> SyncSender<Vec<u8>> {
        self.frames.clone()
    }
}

/// Reads one source until dropped.
pub struct Worker {
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
    _source: Box<dyn std::any::Any>,
}

impl Drop for Worker {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

impl Worker {
    pub fn start(
        channel: Channel,
        source: Source,
        started: Instant,
        peak: Peak,
        sender: Option<&Sender>,
        copies: Vec<Queue>,
        reference: Option<Reference>,
    ) -> Self {
        let stop = Arc::new(AtomicBool::new(false));
        let stopped = stop.clone();
        let frames = sender.map(Sender::handle);
        let Source {
            samples,
            rate,
            _keep,
        } = source;
        let thread = thread::spawn(move || {
            let cleaner = reference.map(|reference| Cleaner::new(rate, reference));
            let rate = if cleaner.is_some() { echo::RATE } else { rate };
            let copies = copies
                .into_iter()
                .map(|queue| (Resampler::new(rate, queue.rate), queue))
                .collect();
            run(
                channel, samples, rate, started, &peak, frames, cleaner, copies, &stopped,
            );
        });
        Self {
            stop,
            thread: Some(thread),
            _source: _keep,
        }
    }
}

#[expect(clippy::too_many_arguments)]
fn run(
    channel: Channel,
    mut samples: Consumer<f32>,
    rate: u32,
    started: Instant,
    peak: &Peak,
    frames: Option<SyncSender<Vec<u8>>>,
    mut cleaner: Option<Cleaner>,
    mut copies: Vec<(Resampler, Queue)>,
    stop: &AtomicBool,
) {
    let mut resampler = Resampler::new(rate, RATE);
    let mut input = Vec::new();
    let mut output = Vec::new();
    while !stop.load(Ordering::Relaxed) {
        thread::sleep(POLL);
        input.clear();
        while let Ok(sample) = samples.pop() {
            input.push(sample);
        }
        if let Some(cleaner) = &mut cleaner {
            let mut clean = Vec::with_capacity(input.len());
            cleaner.process(&input, &mut clean);
            input = clean;
        }
        if input.is_empty() {
            continue;
        }
        peak.raise(
            input
                .iter()
                .fold(0.0, |peak, sample| peak.max(sample.abs())),
        );
        for (resampler, queue) in &mut copies {
            let mut voice = Vec::new();
            resampler.process(&input, &mut voice);
            queue.push(&voice);
        }
        let Some(frames) = &frames else { continue };
        resampler.process(&input, &mut output);
        // The last sample waiting here was heard just now.
        let now = started.elapsed().as_millis() as u64;
        let waiting = output.len() as u64 * 1000 / u64::from(RATE);
        let mut start_ms = now.saturating_sub(waiting);
        let whole = output.len() - output.len() % FRAME;
        for frame in output[..whole].as_chunks::<FRAME>().0 {
            // A full queue means that the engine stopped reading; its loss is reported there.
            let _ = frames.try_send(encode(channel, start_ms, frame));
            start_ms += 20;
        }
        output.drain(..whole);
    }
}

#[cfg(test)]
mod tests {
    use std::io::{BufRead, BufReader, Read};
    use std::net::TcpListener;

    use rtrb::RingBuffer;

    use super::*;

    #[test]
    fn keeps_the_peak_until_it_is_read() {
        let peak = Peak::default();
        peak.raise(0.7);
        peak.raise(0.2);
        assert_eq!(peak.take(), 0.7);
        assert_eq!(peak.take(), 0.0);
    }

    #[test]
    fn sends_frames_to_the_engine() {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let engine = Engine {
            port: listener.local_addr().unwrap().port(),
            token: "secret".into(),
        };
        let sender = Sender::connect(&engine, Voices::default(), |_| {}).unwrap();
        let (mut producer, samples) = RingBuffer::new(48_000);
        for _ in 0..48_000 {
            producer.push(0.5).unwrap();
        }
        let source = Source {
            samples,
            rate: 48_000,
            _keep: Box::new(()),
        };
        let peak = Peak::default();
        let _worker = Worker::start(
            Channel::Meeting,
            source,
            Instant::now(),
            peak.clone(),
            Some(&sender),
            Vec::new(),
            None,
        );

        let mut socket = BufReader::new(listener.accept().unwrap().0);
        let mut token = String::new();
        socket.read_line(&mut token).unwrap();
        assert_eq!(token, "secret\n");
        let mut frame = [0; 11 + FRAME * 2];
        socket.read_exact(&mut frame).unwrap();
        socket.read_exact(&mut frame).unwrap();
        assert_eq!(frame[0], 1);
        assert_eq!(u16::from_le_bytes([frame[9], frame[10]]), 320);
        let sample = i16::from_le_bytes([frame[611], frame[612]]);
        assert!((sample - 16_383).abs() < 200, "{sample}");
        assert_eq!(peak.take(), 0.5);
    }
}
