//! MeetSync audio helper. It exits when the desktop app closes its stdin.

mod apps;
mod capture;
mod devices;
mod echo;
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
use echo::Reference;
use playback::{Original, Queue, Speaker, Voices};
use protocol::{Command, Engine, ErrorCode, Event, Mode, UserOutput};

const LEVEL_INTERVAL: Duration = Duration::from_millis(50);
const APP_INTERVAL: Duration = Duration::from_secs(2);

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
    /// What the loudspeakers play.
    reference: Option<Reference>,
    client_output: Option<String>,
    microphone_id: Option<String>,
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
    wrong_microphone: Option<(String, String)>,
}

impl Helper {
    fn on_lost(&self, code: ErrorCode) -> impl Fn(String) + Send + 'static {
        let inputs = self.inputs.clone();
        move |detail| {
            let _ = inputs.send(Input::Lost(code, detail));
        }
    }

    fn open_speaker(
        &self,
        id: Option<&str>,
        mode: Mode,
        original: Option<Original>,
        code: ErrorCode,
    ) -> io::Result<Option<Speaker>> {
        match Speaker::open(id, mode, original, self.on_lost(code)) {
            Ok(speaker) => Ok(Some(speaker)),
            Err(error) => send_error(code, error).map(|()| None),
        }
    }

    /// The microphone hears the loudspeakers too, so it needs to know what they play.
    fn open_microphone(&self, session: &mut Session, id: Option<&str>) -> io::Result<()> {
        // Release the device before opening it again.
        session.microphone = None;
        match input::microphone(id, self.on_lost(ErrorCode::MicrophoneLost)) {
            Ok(source) => {
                session.microphone = Some(Worker::start(
                    Channel::Microphone,
                    source,
                    session.started,
                    self.microphone_peak.clone(),
                    session.sender.as_ref(),
                    session
                        .client
                        .iter()
                        .map(|speaker| speaker.real_voice.clone())
                        .collect(),
                    session.reference.clone(),
                ));
                Ok(())
            }
            Err(error) => send_error(ErrorCode::MicrophoneUnavailable, error),
        }
    }

    /// With a translated voice, MeetSync plays the meeting itself, so that it can be lowered.
    fn open_meeting(&self, session: &mut Session) -> io::Result<()> {
        session.meeting = None;
        let copy = match &session.user {
            Some(user) => {
                session.reference = user.reference.clone();
                user.real_voice.clone()
            }
            None => {
                let (queue, played) = Queue::new(echo::RATE, echo::RATE);
                session.reference = Some(Reference::new(played, echo::RATE));
                queue
            }
        };
        let mute = session.user.is_some() && meeting::CAN_MUTE;
        match meeting::open(mute, self.on_lost(ErrorCode::MeetingAudioUnavailable)) {
            Ok(source) => {
                session.meeting = Some(Worker::start(
                    Channel::Meeting,
                    source,
                    session.started,
                    self.meeting_peak.clone(),
                    session.sender.as_ref(),
                    vec![copy],
                    None,
                ));
                Ok(())
            }
            Err(error) => send_error(ErrorCode::MeetingAudioUnavailable, error),
        }
    }

    /// A missing microphone or meeting sound is reported, and the other one still runs.
    fn start(&mut self, options: StartOptions) -> io::Result<()> {
        // Release the devices before opening them again.
        self.session = None;
        let client = match &options.client_output {
            Some(id) => self.open_speaker(
                Some(id),
                options.mode,
                None,
                ErrorCode::ClientOutputUnavailable,
            )?,
            None => None,
        };
        let user = match &options.user_output {
            Some(output) => self.open_speaker(
                output.device.as_deref(),
                Mode::Ai,
                Some(Original {
                    audible: meeting::CAN_MUTE,
                    quiet: output.original.clamp(0.0, 1.0),
                }),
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
        let mut session = Session {
            started: Instant::now(),
            sender,
            microphone: None,
            meeting: None,
            client,
            user,
            reference: None,
            client_output: options.client_output,
            microphone_id: options.microphone,
        };
        if options.meeting {
            self.open_meeting(&mut session)?;
        }
        let microphone = session.microphone_id.clone();
        self.open_microphone(&mut session, microphone.as_deref())?;
        if session.microphone.is_none() && session.meeting.is_none() {
            return send(&Event::Stopped);
        }
        self.session = Some(session);
        self.wrong_microphone = None;
        send(&Event::Started)
    }

    /// Only the voice through the virtual microphone needs the right choice in the meeting app.
    fn check_meeting_app(&mut self) -> io::Result<()> {
        let wrong = self.session.as_ref().and_then(|session| {
            session.client.as_ref()?;
            apps::wrong_microphone(session.client_output.as_deref()?)
        });
        if wrong == self.wrong_microphone {
            return Ok(());
        }
        self.wrong_microphone.clone_from(&wrong);
        let (app, microphone) = wrong.unzip();
        send(&Event::WrongMicrophone { app, microphone })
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
        let microphone = session.microphone_id.clone();
        match code {
            ErrorCode::MicrophoneLost => {
                session.microphone_id = None;
                self.open_microphone(&mut session, None)?;
            }
            ErrorCode::MeetingAudioUnavailable => session.meeting = None,
            ErrorCode::ClientOutputUnavailable => session.client = None,
            ErrorCode::UserOutputUnavailable => {
                // Headphones were unplugged. Never move a private voice to the loudspeakers.
                // The meeting app plays the original again as soon as it is not muted.
                session.user = None;
                if session.meeting.is_some() {
                    self.open_meeting(&mut session)?;
                    self.open_microphone(&mut session, microphone.as_deref())?;
                }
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
            }) => self.start(StartOptions {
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
        wrong_microphone: None,
    };
    let mut levels_sent = Instant::now();
    let mut apps_checked = Instant::now();
    loop {
        match inputs.recv_timeout(LEVEL_INTERVAL) {
            Ok(Input::Line(line)) => helper.run(&line)?,
            Ok(Input::Lost(code, detail)) => helper.lost(code, detail)?,
            Ok(Input::Closed) | Err(RecvTimeoutError::Disconnected) => return Ok(()),
            Err(RecvTimeoutError::Timeout) => {}
        }
        helper.report_speaking()?;
        if apps_checked.elapsed() >= APP_INTERVAL {
            apps_checked = Instant::now();
            helper.check_meeting_app()?;
        }
        if helper.session.is_some() && levels_sent.elapsed() >= LEVEL_INTERVAL {
            levels_sent = Instant::now();
            send(&Event::Levels {
                microphone: helper.microphone_peak.take(),
                meeting: helper.meeting_peak.take(),
            })?;
        }
    }
}
