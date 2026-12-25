//! Open an input device and hand its sound to a worker without blocking.

use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
use cpal::{Device, Error, ErrorKind, FromSample, Sample, SampleFormat, SizedSample, Stream};
use rtrb::{Consumer, Producer, RingBuffer};

/// Sound waiting for the worker, in seconds. The worker normally keeps it near zero.
const BUFFER_SECONDS: u32 = 2;

/// Captured mono sound. Dropping `_keep` stops the capture.
pub struct Source {
    pub samples: Consumer<f32>,
    pub rate: u32,
    pub _keep: Box<dyn std::any::Any>,
}

fn open<T>(
    device: &Device,
    config: cpal::StreamConfig,
    mut producer: Producer<f32>,
    on_lost: impl Fn(String) + Send + 'static,
) -> Result<Stream, Error>
where
    T: SizedSample,
    f32: FromSample<T>,
{
    let channels = usize::from(config.channels).max(1);
    device.build_input_stream(
        config,
        // Runs on the real-time audio thread: no locks, no allocation.
        move |samples: &[T], _: &_| {
            for frame in samples.chunks_exact(channels) {
                let sum: f32 = frame.iter().map(|sample| f32::from_sample(*sample)).sum();
                // Sound is dropped only if the worker has stopped for two seconds.
                let _ = producer.push(sum / channels as f32);
            }
        },
        move |error: Error| match error.kind() {
            // The stream continues after these.
            ErrorKind::DeviceChanged | ErrorKind::Xrun | ErrorKind::RealtimeDenied => {}
            _ => on_lost(error.to_string()),
        },
        None,
    )
}

pub fn open_device(
    device: &Device,
    on_lost: impl Fn(String) + Send + 'static,
) -> Result<(Consumer<f32>, u32, Stream), String> {
    let text = |error: Error| error.to_string();
    let supported = device.default_input_config().map_err(text)?;
    let format = supported.sample_format();
    let config: cpal::StreamConfig = supported.into();
    let rate = config.sample_rate;
    let (producer, samples) = RingBuffer::new((rate * BUFFER_SECONDS) as usize);
    let stream = match format {
        SampleFormat::F32 => open::<f32>(device, config, producer, on_lost),
        SampleFormat::I16 => open::<i16>(device, config, producer, on_lost),
        SampleFormat::I32 => open::<i32>(device, config, producer, on_lost),
        other => return Err(format!("unsupported sample format {other}")),
    }
    .map_err(text)?;
    stream.play().map_err(text)?;
    Ok((samples, rate, stream))
}

pub fn microphone(
    id: Option<&str>,
    on_lost: impl Fn(String) + Send + 'static,
) -> Result<Source, String> {
    let host = cpal::default_host();
    let device = match id {
        Some(id) => id.parse().ok().and_then(|id| host.device_by_id(&id)),
        None => host.default_input_device(),
    }
    .ok_or("device not found")?;
    let (samples, rate, stream) = open_device(&device, on_lost)?;
    Ok(Source {
        samples,
        rate,
        _keep: Box::new(stream),
    })
}
