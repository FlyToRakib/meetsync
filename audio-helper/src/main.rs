//! MeetSync audio helper. It exits when the desktop app closes its stdin.

mod devices;
mod meter;
mod protocol;

use std::io::{self, BufRead, Write};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::Duration;

use protocol::{Command, ErrorCode, Event};

const LEVEL_INTERVAL: Duration = Duration::from_millis(50);

enum Input {
    Line(String),
    MicrophoneLost(String),
    Closed,
}

fn send(event: &Event) -> io::Result<()> {
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, event)?;
    out.write_all(b"\n")?;
    out.flush()
}

fn send_error(code: ErrorCode, detail: impl ToString) -> io::Result<()> {
    send(&Event::Error {
        code,
        detail: detail.to_string(),
    })
}

fn main() -> io::Result<()> {
    let (sender, inputs) = mpsc::channel();
    let lines = sender.clone();
    thread::spawn(move || {
        for line in io::stdin().lock().lines().map_while(Result::ok) {
            if lines.send(Input::Line(line)).is_err() {
                return;
            }
        }
        // Nothing is left to do if the main thread has already gone.
        let _ = lines.send(Input::Closed);
    });

    send(&Event::Ready {
        version: env!("CARGO_PKG_VERSION"),
    })?;

    let peak = meter::Peak::default();
    let mut stream = None;
    loop {
        let input = if stream.is_some() {
            match inputs.recv_timeout(LEVEL_INTERVAL) {
                Ok(input) => input,
                Err(RecvTimeoutError::Timeout) => {
                    send(&Event::Level { peak: peak.take() })?;
                    continue;
                }
                Err(RecvTimeoutError::Disconnected) => return Ok(()),
            }
        } else {
            match inputs.recv() {
                Ok(input) => input,
                Err(_) => return Ok(()),
            }
        };

        match input {
            Input::Closed => return Ok(()),
            Input::MicrophoneLost(detail) => {
                stream = None;
                send_error(ErrorCode::MicrophoneLost, detail)?;
            }
            Input::Line(line) => match serde_json::from_str(&line) {
                Ok(Command::ListDevices) => match devices::list() {
                    Ok(devices) => send(&Event::Devices { devices })?,
                    Err(error) => send_error(ErrorCode::DevicesUnavailable, error)?,
                },
                Ok(Command::StartMeter { device }) => {
                    let lost = sender.clone();
                    let on_lost = move |detail| {
                        let _ = lost.send(Input::MicrophoneLost(detail));
                    };
                    // Close the old stream before opening another.
                    drop(stream.take());
                    match meter::start(device.as_deref(), &peak, on_lost) {
                        Ok(started) => stream = Some(started),
                        Err(error) => send_error(ErrorCode::MicrophoneUnavailable, error)?,
                    }
                }
                Ok(Command::StopMeter) => stream = None,
                Err(error) => send_error(ErrorCode::InvalidCommand, error)?,
            },
        }
    }
}
