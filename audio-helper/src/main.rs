//! MeetSync audio helper. It exits when the desktop app closes its stdin.

mod capture;
mod devices;
mod input;
mod meeting;
mod playback;
mod protocol;
mod resample;

use std::io::{self, BufRead, Write};
use std::sync::mpsc::{self, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

use capture::{Channel, Peak, Sender, Worker};
use playback::{Speaker, Voices};
use protocol::{Command, Engine, ErrorCode, Event, Mode, UserOutput};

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
    client: Option<Speaker>,
    user: Option<Speaker>,
}

impl Session {
    fn speaking(&self) -> (bool, bool) {
        let speaking = |speaker: &Option<Speaker>| speaker.as_ref().is_some_and(Speaker::speaking);
        (speaking(&self.client), speaking(&self.user))
    }
}

struct StartOptions {
    microphone: Option<String>,
    meeting: bool,
    engine: Option<Engine>,
    client_output: Option<String>,
    user_output: Option<UserOutput>,
    mode: Mode,
}

struct Helper {
    inputs: mpsc::Sender<Input>,
    microphone_peak: Peak,
    meeting_peak: Peak,
    session: Option<Session>,
    speaking: (bool, bool),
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
        client: Option<&Speaker>,
    ) -> Result<Worker, String> {
        let source = input::microphone(id, self.on_lost(ErrorCode::MicrophoneLost))?;
        Ok(Worker::start(
            Channel::Microphone,
            source,
            started,
            self.microphone_peak.clone(),
            sender,
            client.map(|speaker| speaker.real_voice.clone()),
        ))
    }

    fn open_speaker(
        &self,
        id: Option<&str>,
        mode: Mode,
        code: ErrorCode,
    ) -> io::Result<Option<Speaker>> {
        match Speaker::open(id, mode, self.on_lost(code)) {
            Ok(speaker) => Ok(Some(speaker)),
            Err(error) => send_error(code, error).map(|()| None),
        }
    }

    /// A missing microphone or meeting sound is reported, and the other one still runs.
    fn start(&mut self, options: &StartOptions) -> io::Result<()> {
        // Release the devices before opening them again.
        self.session = None;
        let started = Instant::now();
        let client = match &options.client_output {
            Some(id) => {
                self.open_speaker(Some(id), options.mode, ErrorCode::ClientOutputUnavailable)?
            }
            None => None,
        };
        let user = match &options.user_output {
            Some(output) => self.open_speaker(
                output.device.as_deref(),
                Mode::Ai,
                ErrorCode::UserOutputUnavailable,
            )?,
            None => None,
        };
        let voices = Voices {
            client: client.as_ref().map(|speaker| speaker.speech.clone()),
            user: user.as_ref().map(|speaker| speaker.speech.clone()),
        };
        let sender = match &options.engine {
            Some(engine) => {
                match Sender::connect(engine, voices, self.on_lost(ErrorCode::EngineUnavailable)) {
                    Ok(sender) => Some(sender),
                    Err(error) => return send_error(ErrorCode::EngineUnavailable, error),
                }
            }
            None => None,
        };
        let microphone = match self.open_microphone(
            options.microphone.as_deref(),
            started,
            sender.as_ref(),
            client.as_ref(),
        ) {
            Ok(worker) => Some(worker),
            Err(error) => {
                send_error(ErrorCode::MicrophoneUnavailable, error)?;
                None
            }
        };
        let meeting = if options.meeting {
            match meeting::open(self.on_lost(ErrorCode::MeetingAudioUnavailable)) {
                Ok(source) => Some(Worker::start(
                    Channel::Meeting,
                    source,
                    started,
                    self.meeting_peak.clone(),
                    sender.as_ref(),
                    None,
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
            client,
            user,
        });
        send(&Event::Started)
    }

    fn report_speaking(&mut self) -> io::Result<()> {
        let speaking = self
            .session
            .as_ref()
            .map_or((false, false), Session::speaking);
        if speaking == self.speaking {
            return Ok(());
        }
        self.speaking = speaking;
        let (client, user) = speaking;
        send(&Event::Speaking { client, user })
    }

    fn lost(&mut self, code: ErrorCode, detail: String) -> io::Result<()> {
        let Some(mut session) = self.session.take() else {
            return Ok(());
        };
        send_error(code, detail)?;
        match code {
            ErrorCode::MicrophoneLost => {
                session.microphone = None;
                match self.open_microphone(
                    None,
                    session.started,
                    session.sender.as_ref(),
                    session.client.as_ref(),
                ) {
                    Ok(worker) => session.microphone = Some(worker),
                    Err(error) => send_error(ErrorCode::MicrophoneUnavailable, error)?,
                }
            }
            ErrorCode::MeetingAudioUnavailable => session.meeting = None,
            ErrorCode::ClientOutputUnavailable => session.client = None,
            ErrorCode::UserOutputUnavailable => {
                // Headphones were unplugged. Never move a private voice to the loudspeakers.
                session.user = None;
            }
            // The user's real voice must still reach the client.
            ErrorCode::EngineUnavailable if session.client.is_some() => session.sender = None,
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
                client_output,
                user_output,
                mode,
            }) => self.start(&StartOptions {
                microphone,
                meeting,
                engine,
                client_output,
                user_output,
                mode,
            }),
            Ok(Command::SetMode { mode }) => {
                if let Some(client) = self.session.as_ref().and_then(|it| it.client.as_ref()) {
                    client.set_mode(mode);
                }
                Ok(())
            }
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
        speaking: (false, false),
    };
    let mut levels_sent = Instant::now();
    loop {
        match inputs.recv_timeout(LEVEL_INTERVAL) {
            Ok(Input::Line(line)) => helper.run(&line)?,
            Ok(Input::Lost(code, detail)) => helper.lost(code, detail)?,
            Ok(Input::Closed) | Err(RecvTimeoutError::Disconnected) => return Ok(()),
            Err(RecvTimeoutError::Timeout) => {}
        }
        helper.report_speaking()?;
        if helper.session.is_some() && levels_sent.elapsed() >= LEVEL_INTERVAL {
            levels_sent = Instant::now();
            send(&Event::Levels {
                microphone: helper.microphone_peak.take(),
                meeting: helper.meeting_peak.take(),
            })?;
        }
    }
}
