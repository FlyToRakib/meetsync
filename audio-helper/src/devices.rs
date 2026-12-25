//! List the computer's audio devices.

use cpal::Device as AudioDevice;
use cpal::traits::{DeviceTrait, HostTrait};

use crate::protocol::{Device, Direction};

fn describe(device: &AudioDevice, direction: Direction, default: Option<&str>) -> Option<Device> {
    let id = device.id().ok()?.to_string();
    let name = device
        .description()
        .map_or_else(|_| id.clone(), |description| description.name().to_owned());
    Some(Device {
        is_default: default == Some(id.as_str()),
        id,
        name,
        direction,
    })
}

/// A device that disappears while being read is skipped.
pub fn list() -> Result<Vec<Device>, cpal::Error> {
    let host = cpal::default_host();
    let id = |device: AudioDevice| device.id().ok().map(|id| id.to_string());
    let default_input = host.default_input_device().and_then(id);
    let default_output = host.default_output_device().and_then(id);

    let inputs = host
        .input_devices()?
        .filter_map(|device| describe(&device, Direction::Input, default_input.as_deref()));
    let mut devices: Vec<Device> = inputs.collect();
    let outputs = host
        .output_devices()?
        .filter_map(|device| describe(&device, Direction::Output, default_output.as_deref()));
    devices.extend(outputs);
    Ok(devices)
}
