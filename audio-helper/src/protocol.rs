//! JSON lines exchanged with the desktop app over stdin and stdout.

use serde::{Deserialize, Serialize};

/// Where captured sound is sent.
#[derive(Clone, Debug, Deserialize, PartialEq)]
#[serde(deny_unknown_fields)]
pub struct Engine {
    pub port: u16,
    pub token: String,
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
    Ready { version: &'static str },
    Devices { devices: Vec<Device> },
    Levels { microphone: f32, meeting: f32 },
    Started,
    Stopped,
    Error { code: ErrorCode, detail: String },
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
                })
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
