//! A Core Audio process tap, read through a private aggregate device.
#![allow(unsafe_code)]

use std::ffi::{CStr, c_void};
use std::ptr::NonNull;
use std::time::Duration;

use cpal::traits::HostTrait;
use objc2::rc::Retained;
use objc2::runtime::AnyObject;
use objc2::{AnyThread, ClassType};
use objc2_core_audio::{
    AudioHardwareCreateAggregateDevice, AudioHardwareCreateProcessTap,
    AudioHardwareDestroyAggregateDevice, AudioHardwareDestroyProcessTap,
    AudioObjectGetPropertyData, AudioObjectID, AudioObjectPropertyAddress, CATapDescription,
    CATapMuteBehavior, kAudioAggregateDeviceIsPrivateKey, kAudioAggregateDeviceNameKey,
    kAudioAggregateDeviceTapAutoStartKey, kAudioAggregateDeviceTapListKey,
    kAudioAggregateDeviceUIDKey, kAudioHardwarePropertyTranslatePIDToProcessObject,
    kAudioObjectPropertyElementMain, kAudioObjectPropertyScopeGlobal, kAudioObjectSystemObject,
    kAudioSubTapDriftCompensationKey, kAudioSubTapUIDKey,
};
use objc2_core_foundation::CFDictionary;
use objc2_foundation::{NSArray, NSDictionary, NSNumber, NSString};

use crate::input::{Source, open_device};

/// Both objects stay in the system until they are destroyed.
struct Tap {
    tap: AudioObjectID,
    device: AudioObjectID,
}

impl Drop for Tap {
    fn drop(&mut self) {
        // SAFETY: both IDs came from the matching create calls. Zero is ignored by the system.
        unsafe {
            AudioHardwareDestroyAggregateDevice(self.device);
            AudioHardwareDestroyProcessTap(self.tap);
        }
    }
}

fn check(status: i32, action: &str) -> Result<(), String> {
    if status == 0 {
        Ok(())
    } else {
        Err(format!("{action} failed with status {status}"))
    }
}

fn key(name: &CStr) -> Retained<NSString> {
    NSString::from_str(&name.to_string_lossy())
}

/// The system's audio object for this process, needed to leave out our own sound.
fn own_process() -> Result<AudioObjectID, String> {
    let address = AudioObjectPropertyAddress {
        mSelector: kAudioHardwarePropertyTranslatePIDToProcessObject,
        mScope: kAudioObjectPropertyScopeGlobal,
        mElement: kAudioObjectPropertyElementMain,
    };
    let pid = std::process::id();
    let mut object: AudioObjectID = 0;
    let mut size = size_of::<AudioObjectID>() as u32;
    // SAFETY: every pointer refers to a live local of the size that is passed.
    let status = unsafe {
        AudioObjectGetPropertyData(
            kAudioObjectSystemObject as AudioObjectID,
            NonNull::from(&address),
            size_of::<u32>() as u32,
            (&raw const pid).cast::<c_void>(),
            NonNull::from(&mut size),
            NonNull::from(&mut object).cast(),
        )
    };
    check(status, "finding this process")?;
    if object == 0 {
        return Err("this process has no audio object".into());
    }
    Ok(object)
}

fn create_tap(mute: bool) -> Result<(Tap, String), String> {
    let own = NSArray::from_retained_slice(&[NSNumber::new_u32(own_process()?)]);
    // SAFETY: plain Objective-C calls with valid objects.
    let (description, tap_uid) = unsafe {
        let description =
            CATapDescription::initMonoGlobalTapButExcludeProcesses(CATapDescription::alloc(), &own);
        // The system unmutes the other apps by itself when the capture ends or this process dies.
        description.setMuteBehavior(if mute {
            CATapMuteBehavior::MutedWhenTapped
        } else {
            CATapMuteBehavior::Unmuted
        });
        description.setPrivate(true);
        description.setName(&NSString::from_str("MeetSync meeting audio"));
        let uid = description.UUID().UUIDString();
        (description, uid)
    };
    let mut created = Tap { tap: 0, device: 0 };
    // SAFETY: `created.tap` outlives the call.
    let status = unsafe { AudioHardwareCreateProcessTap(Some(&description), &mut created.tap) };
    check(status, "creating the audio tap")?;

    let uid = format!("org.meetsync.tap.{}", tap_uid);
    let yes = NSNumber::new_bool(true);
    let sub_tap = NSDictionary::<NSString, AnyObject>::from_slices(
        &[
            &*key(kAudioSubTapUIDKey),
            &*key(kAudioSubTapDriftCompensationKey),
        ],
        &[tap_uid.as_super().as_super(), yes.as_ref()],
    );
    let taps = NSArray::from_retained_slice(&[sub_tap]);
    let settings = NSDictionary::<NSString, AnyObject>::from_slices(
        &[
            &*key(kAudioAggregateDeviceNameKey),
            &*key(kAudioAggregateDeviceUIDKey),
            &*key(kAudioAggregateDeviceTapListKey),
            &*key(kAudioAggregateDeviceTapAutoStartKey),
            &*key(kAudioAggregateDeviceIsPrivateKey),
        ],
        &[
            NSString::from_str("MeetSync meeting audio").as_ref(),
            NSString::from_str(&uid).as_ref(),
            taps.as_ref(),
            yes.as_ref(),
            yes.as_ref(),
        ],
    );
    // SAFETY: NSDictionary and CFDictionary are the same type to the system.
    let status = unsafe {
        let settings = &*(Retained::as_ptr(&settings).cast::<CFDictionary>());
        AudioHardwareCreateAggregateDevice(settings, NonNull::from(&mut created.device))
    };
    check(status, "creating the capture device")?;
    Ok((created, uid))
}

/// With `mute`, only MeetSync plays the captured sound.
pub fn open(mute: bool, on_lost: impl Fn(String) + Send + 'static) -> Result<Source, String> {
    let (tap, uid) = create_tap(mute)?;
    let id = format!("coreaudio:{uid}")
        .parse()
        .map_err(|_| "invalid capture device")?;
    let host = cpal::default_host();
    // The system needs a moment before a new device can be used.
    let device = (0..20)
        .find_map(|_| {
            host.device_by_id(&id).or_else(|| {
                std::thread::sleep(Duration::from_millis(50));
                None
            })
        })
        .ok_or("the capture device did not appear")?;
    let (samples, rate, stream) = open_device(&device, on_lost)?;
    Ok(Source {
        samples,
        rate,
        // The stream must stop before the tap is destroyed; tuples drop in order.
        _keep: Box::new((stream, tap)),
    })
}
