//! WASAPI process loopback: everything except this process and its children.

use std::collections::VecDeque;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::mpsc;
use std::thread::{self, JoinHandle};

use rtrb::{Producer, RingBuffer};
use wasapi::{AudioClient, Direction, SampleType, StreamMode, WaveFormat, initialize_mta};

use crate::input::Source;

const RATE: u32 = 48_000;
const WAIT_MS: u32 = 200;

struct Capture {
    stop: Arc<AtomicBool>,
    thread: Option<JoinHandle<()>>,
}

impl Drop for Capture {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

fn run(
    mut producer: Producer<f32>,
    stop: &AtomicBool,
    started: &mpsc::Sender<Result<(), String>>,
) -> Result<(), String> {
    let text = |error: wasapi::WasapiError| error.to_string();
    initialize_mta().ok().map_err(|error| error.to_string())?;
    let format = WaveFormat::new(32, 32, SampleType::Float, RATE as usize, 1, None);
    let mut client =
        AudioClient::new_application_loopback_client(std::process::id(), false).map_err(text)?;
    let mode = StreamMode::EventsShared {
        autoconvert: true,
        buffer_duration_hns: 0,
    };
    client
        .initialize_client(&format, Direction::Capture, mode, None)
        .map_err(text)?;
    let ready = client.set_get_eventhandle().map_err(text)?;
    let capture = client.get_audiocaptureclient().map_err(text)?;
    client.start_stream().map_err(text)?;
    let _ = started.send(Ok(()));

    let mut bytes = VecDeque::new();
    while !stop.load(Ordering::Relaxed) {
        // No event arrives while nothing is playing, which is not an error.
        let _ = ready.wait_for_event(WAIT_MS);
        while capture.get_next_packet_size().map_err(text)?.unwrap_or(0) > 0 {
            capture
                .read_from_device_to_deque(&mut bytes)
                .map_err(text)?;
        }
        while bytes.len() >= 4 {
            let mut sample = [0; 4];
            for byte in &mut sample {
                *byte = bytes.pop_front().unwrap_or_default();
            }
            let _ = producer.push(f32::from_le_bytes(sample));
        }
    }
    client.stop_stream().map_err(text)
}

/// Windows cannot mute what it captures, so the first value is not used.
pub fn open(_: bool, on_lost: impl Fn(String) + Send + 'static) -> Result<Source, String> {
    let (producer, samples) = RingBuffer::new(RATE as usize * 2);
    let stop = Arc::new(AtomicBool::new(false));
    let (started, result) = mpsc::channel();
    let stopped = stop.clone();
    let thread = thread::spawn(move || {
        if let Err(error) = run(producer, &stopped, &started) {
            // Before the start, the caller is waiting; afterwards, nobody is.
            if started.send(Err(error.clone())).is_err() {
                on_lost(error);
            }
        }
    });
    let capture = Capture {
        stop,
        thread: Some(thread),
    };
    result
        .recv()
        .unwrap_or_else(|_| Err("capture stopped".into()))?;
    Ok(Source {
        samples,
        rate: RATE,
        _keep: Box::new(capture),
    })
}
