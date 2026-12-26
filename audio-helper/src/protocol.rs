//! JSON lines exchanged with the desktop app over stdin and stdout.

use serde::{Deserialize, Serialize};

/// Where captured sound is sent.
#[derive(Clone, Debug, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Engine {
    pub port: u16,
    pub token: String,
}

/// Without a device, the system default is used.
#[derive(Debug, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct UserOutput {
    pub device: Option<String>,
    /// Loudness of the original voice during a translation, from 0 to 1.
    #[serde(default)]
    pub original: f32,
}

/// What the client hears.
#[derive(Clone, Copy, Debug, Default, Deserialize, PartialEq)]
#[serde(rename_all = "snake_case")]
pub enum Mode {
    #[default]
    Real,
    Ai,
    Muted,
}

#[derive(Debug, Deserialize, PartialEq)]
#[serde(tag = "cmd", rename_all = "snake_case", deny_unknown_fields)]
pub enum Command {
    ListDevices,
    /// Without a microphone, the system default is used. Without an engine, only levels
    /// are reported.
    Start {
        microphone: Option<String>,
        meeting: bool,
        engine: Option<Engine>,
        /// The virtual microphone that the meeting app listens to.
        #[serde(default)]
        client_output: Option<String>,
        /// Play translated voices to the user.
        #[serde(default)]
        user_output: Option<UserOutput>,
        #[serde(default)]
        mode: Mode,
    },
    /// Change what the client hears.
    SetMode {
        mode: Mode,
    },
    Stop,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Direction {
    Input,
    Output,
}

#[derive(Debug, PartialEq, Serialize)]
pub struct Device {
    pub id: String,
    pub name: String,
    pub direction: Direction,
    pub is_default: bool,
}

#[derive(Debug, PartialEq, Serialize)]
#[serde(tag = "event", rename_all = "snake_case")]
pub enum Event {
    Ready {
        version: &'static str,
    },
    Devices {
        devices: Vec<Device>,
    },
    Levels {
        microphone: f32,
        meeting: f32,
    },
    /// Whether a voice is playing to the client or to the user.
    Speaking {
        client: bool,
        user: bool,
    },
    /// The app and the real microphone that it uses, or nothing when all is well.
    WrongMicrophone {
        app: Option<String>,
        microphone: Option<String>,
    },
    Started,
    Stopped,
    Error {
        code: ErrorCode,
        detail: String,
    },
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ErrorCode {
    InvalidCommand,
    DevicesUnavailable,
    MicrophoneUnavailable,
    /// Capture continues with the default microphone if there is one.
    MicrophoneLost,
    MeetingAudioUnavailable,
    EngineUnavailable,
    ClientOutputUnavailable,
    UserOutputUnavailable,
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_commands() {
        let parse = |text| serde_json::from_str::<Command>(text);
        assert_eq!(
            parse(r#"{"cmd":"list_devices"}"#).unwrap(),
            Command::ListDevices
        );
        assert_eq!(
            parse(
                r#"{"cmd":"start","microphone":null,"meeting":true,"engine":{"port":9,"token":"t"}}"#
            )
            .unwrap(),
            Command::Start {
                microphone: None,
                meeting: true,
                engine: Some(Engine {
                    port: 9,
                    token: "t".into()
                }),
                client_output: None,
                user_output: None,
                mode: Mode::Real,
            }
        );
        assert!(parse(r#"{"cmd":"format_disk"}"#).is_err());
        assert!(parse("not json").is_err());
    }

    #[test]
    fn writes_events() {
        let event = Event::Error {
            code: ErrorCode::MicrophoneLost,
            detail: "unplugged".into(),
        };
        assert_eq!(
            serde_json::to_string(&event).unwrap(),
            r#"{"event":"error","code":"microphone_lost","detail":"unplugged"}"#
        );
    }
}
