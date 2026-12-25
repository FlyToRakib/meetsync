//! Microphone level meter. Sound is measured and discarded, never stored.

use std::sync::Arc;
use std::sync::atomic::{AtomicU32, Ordering};

use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
use cpal::{Device, Error, ErrorKind, FromSample, Sample, SampleFormat, SizedSample, Stream};

/// Shared with the audio callback, which must never lock or allocate.
#[derive(Clone, Default)]
pub struct Peak(Arc<AtomicU32>);

impl Peak {
    fn raise(&self, value: f32) {
        // Bits of non-negative floats sort in the same order as the floats.
        self.0.fetch_max(value.to_bits(), Ordering::Relaxed);
    }

    /// Return the highest level since the last call.
    pub fn take(&self) -> f32 {
        f32::from_bits(self.0.swap(0, Ordering::Relaxed))
    }
}

pub fn measure<T>(samples: &[T]) -> f32
where
    T: Sample,
    f32: FromSample<T>,
{
    samples
        .iter()
        .map(|sample| f32::from_sample(*sample).abs())
        .fold(0.0, f32::max)
        .min(1.0)
}

fn open<T>(
    device: &Device,
    config: cpal::StreamConfig,
    peak: Peak,
    on_lost: impl Fn(String) + Send + 'static,
) -> Result<Stream, Error>
where
    T: SizedSample,
    f32: FromSample<T>,
{
    device.build_input_stream(
        config,
        move |samples: &[T], _: &_| peak.raise(measure(samples)),
        move |error: Error| match error.kind() {
            // The stream continues after these.
            ErrorKind::DeviceChanged | ErrorKind::Xrun | ErrorKind::RealtimeDenied => {}
            _ => on_lost(error.to_string()),
        },
        None,
    )
}

/// The meter runs until the returned stream is dropped.
pub fn start(
    id: Option<&str>,
    peak: &Peak,
    on_lost: impl Fn(String) + Send + 'static,
) -> Result<Stream, String> {
    let host = cpal::default_host();
    let device = match id {
        Some(id) => id.parse().ok().and_then(|id| host.device_by_id(&id)),
        None => host.default_input_device(),
    }
    .ok_or("device not found")?;
    let supported = device
        .default_input_config()
        .map_err(|error| error.to_string())?;
    let format = supported.sample_format();
    let config = supported.into();
    let peak = peak.clone();
    let stream = match format {
        SampleFormat::F32 => open::<f32>(&device, config, peak, on_lost),
        SampleFormat::I16 => open::<i16>(&device, config, peak, on_lost),
        SampleFormat::I32 => open::<i32>(&device, config, peak, on_lost),
        other => return Err(format!("unsupported sample format {other}")),
    }
    .map_err(|error| error.to_string())?;
    stream.play().map_err(|error| error.to_string())?;
    Ok(stream)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn measures_the_loudest_sample() {
        assert_eq!(measure(&[0.1_f32, -0.5, 0.2]), 0.5);
        assert_eq!(measure(&[i16::MIN, 0]), 1.0);
        assert_eq!(measure::<f32>(&[]), 0.0);
    }

    #[test]
    fn keeps_the_peak_until_it_is_read() {
        let peak = Peak::default();
        peak.raise(0.7);
        peak.raise(0.2);
        assert_eq!(peak.take(), 0.7);
        assert_eq!(peak.take(), 0.0);
    }
}
