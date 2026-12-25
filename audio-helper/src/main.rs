//! MeetSync audio helper. It exits when the desktop app closes its stdin.

mod capture;
mod devices;
mod input;
mod meeting;
mod protocol;
mod resample;

use std::io::{self, BufRead, Write};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

use capture::{Channel, Peak, Sender, Worker};
use protocol::{Command, Engine, ErrorCode, Event};

const LEVEL_INTERVAL: Duration = Duration::from_millis(50);

enum Input {
    Line(String),
    Lost(ErrorCode, String),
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

struct Session {
    started: Instant,
    sender: Option<Sender>,
    microphone: Option<Worker>,
    meeting: Option<Worker>,
}

struct Helper {
    inputs: mpsc::Sender<Input>,
    microphone_peak: Peak,
    meeting_peak: Peak,
    session: Option<Session>,
}

impl Helper {
    fn on_lost(&self, code: ErrorCode) -> impl Fn(String) + Send + 'static {
        let inputs = self.inputs.clone();
        move |detail| {
            let _ = inputs.send(Input::Lost(code, detail));
        }
    }

    fn open_microphone(
        &self,
        id: Option<&str>,
        started: Instant,
        sender: Option<&Sender>,
    ) -> Result<Worker, String> {
        let source = input::microphone(id, self.on_lost(ErrorCode::MicrophoneLost))?;
        let peak = self.microphone_peak.clone();
        Ok(Worker::start(
            Channel::Microphone,
            source,
            started,
            peak,
            sender,
        ))
    }

    /// A missing microphone or meeting sound is reported, and the other one still runs.
    fn start(
        &mut self,
        microphone: Option<&str>,
        meeting: bool,
        engine: Option<&Engine>,
    ) -> io::Result<()> {
        // Release the devices before opening them again.
        self.session = None;
        let started = Instant::now();
        let sender = match engine {
            Some(engine) => {
                match Sender::connect(engine, self.on_lost(ErrorCode::EngineUnavailable)) {
                    Ok(sender) => Some(sender),
                    Err(error) => return send_error(ErrorCode::EngineUnavailable, error),
                }
            }
            None => None,
        };
        let microphone = match self.open_microphone(microphone, started, sender.as_ref()) {
            Ok(worker) => Some(worker),
            Err(error) => {
                send_error(ErrorCode::MicrophoneUnavailable, error)?;
                None
            }
        };
        let meeting = if meeting {
            match meeting::open(self.on_lost(ErrorCode::MeetingAudioUnavailable)) {
                Ok(source) => Some(Worker::start(
                    Channel::Meeting,
                    source,
                    started,
                    self.meeting_peak.clone(),
                    sender.as_ref(),
                )),
                Err(error) => {
                    send_error(ErrorCode::MeetingAudioUnavailable, error)?;
                    None
                }
            }
        } else {
            None
        };
        if microphone.is_none() && meeting.is_none() {
            return send(&Event::Stopped);
        }
        self.session = Some(Session {
            started,
            sender,
            microphone,
            meeting,
        });
        send(&Event::Started)
    }

    fn lost(&mut self, code: ErrorCode, detail: String) -> io::Result<()> {
        let Some(mut session) = self.session.take() else {
            return Ok(());
        };
        send_error(code, detail)?;
        match code {
            ErrorCode::MicrophoneLost => {
                session.microphone = None;
                match self.open_microphone(None, session.started, session.sender.as_ref()) {
                    Ok(worker) => session.microphone = Some(worker),
                    Err(error) => send_error(ErrorCode::MicrophoneUnavailable, error)?,
                }
            }
            ErrorCode::MeetingAudioUnavailable => session.meeting = None,
            // Nothing can receive the sound any more.
            _ => return send(&Event::Stopped),
        }
        self.session = Some(session);
        Ok(())
    }

    fn run(&mut self, line: &str) -> io::Result<()> {
        match serde_json::from_str(line) {
            Ok(Command::ListDevices) => match devices::list() {
                Ok(devices) => send(&Event::Devices { devices }),
                Err(error) => send_error(ErrorCode::DevicesUnavailable, error),
            },
            Ok(Command::Start {
                microphone,
                meeting,
                engine,
            }) => self.start(microphone.as_deref(), meeting, engine.as_ref()),
            Ok(Command::Stop) => {
                self.session = None;
                send(&Event::Stopped)
            }
            Err(error) => send_error(ErrorCode::InvalidCommand, error),
        }
    }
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

    let mut helper = Helper {
        inputs: sender,
        microphone_peak: Peak::default(),
        meeting_peak: Peak::default(),
        session: None,
    };
    loop {
        match inputs.recv_timeout(LEVEL_INTERVAL) {
            Ok(Input::Line(line)) => helper.run(&line)?,
            Ok(Input::Lost(code, detail)) => helper.lost(code, detail)?,
            Ok(Input::Closed) | Err(RecvTimeoutError::Disconnected) => return Ok(()),
            Err(RecvTimeoutError::Timeout) if helper.session.is_some() => send(&Event::Levels {
                microphone: helper.microphone_peak.take(),
                meeting: helper.meeting_peak.take(),
            })?,
            Err(RecvTimeoutError::Timeout) => {}
        }
    }
}
