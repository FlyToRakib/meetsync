//! JSON lines exchanged with the desktop app over stdin and stdout.

use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize, PartialEq)]
#[serde(tag = "cmd", rename_all = "snake_case", deny_unknown_fields)]
pub enum Command {
    ListDevices,
    /// Without a device, the system default microphone is used.
    StartMeter {
        device: Option<String>,
    },
    StopMeter,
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
    Level { peak: f32 },
    Error { code: ErrorCode, detail: String },
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ErrorCode {
    InvalidCommand,
    DevicesUnavailable,
    MicrophoneUnavailable,
    MicrophoneLost,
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
            parse(r#"{"cmd":"start_meter","device":null}"#).unwrap(),
            Command::StartMeter { device: None }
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
