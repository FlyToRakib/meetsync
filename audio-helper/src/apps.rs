//! Notice when the meeting app listens to the wrong microphone.
#![cfg_attr(target_os = "macos", allow(unsafe_code))]

/// Apps that people hold meetings in, by the start of their identifier.
#[cfg(any(target_os = "macos", test))]
const MEETING_APPS: [(&str, &str); 12] = [
    ("com.google.Chrome", "Google Chrome"),
    ("com.apple.WebKit", "Safari"),
    ("com.microsoft.edgemac", "Microsoft Edge"),
    ("company.thebrowser", "Arc"),
    ("com.brave.Browser", "Brave"),
    ("org.mozilla.firefox", "Firefox"),
    ("com.operasoftware.Opera", "Opera"),
    ("com.vivaldi.Vivaldi", "Vivaldi"),
    ("us.zoom", "Zoom"),
    ("com.microsoft.teams", "Microsoft Teams"),
    ("com.tinyspeck.slackmacgap", "Slack"),
    ("com.cisco.webex", "Webex"),
];

/// An app that is listening, and the microphones it listens to.
#[cfg(any(target_os = "macos", test))]
struct Listening {
    app: String,
    /// Identifier and name.
    microphones: Vec<(String, String)>,
}

/// The first meeting app that hears a real microphone, unless one hears the virtual one.
#[cfg(any(target_os = "macos", test))]
fn mistake(apps: &[Listening], wanted: &str) -> Option<(String, String)> {
    let meetings: Vec<(&str, &Listening)> = apps
        .iter()
        .filter_map(|listening| {
            let (_, name) = MEETING_APPS
                .iter()
                .find(|(start, _)| listening.app.starts_with(start))?;
            Some((*name, listening))
        })
        .collect();
    let right = |listening: &Listening| listening.microphones.iter().any(|(id, _)| id == wanted);
    if meetings.iter().any(|(_, listening)| right(listening)) {
        return None;
    }
    meetings.iter().find_map(|(name, listening)| {
        let (_, microphone) = listening.microphones.first()?;
        Some(((*name).to_owned(), microphone.clone()))
    })
}

/// The meeting app and the wrong microphone it uses, when the client should hear `wanted`.
#[cfg(target_os = "macos")]
pub fn wrong_microphone(wanted: &str) -> Option<(String, String)> {
    let wanted = wanted.strip_prefix("coreaudio:").unwrap_or(wanted);
    mistake(&macos::listening(), wanted)
}

/// Windows shows the choice in the meeting app only.
#[cfg(not(target_os = "macos"))]
pub fn wrong_microphone(_: &str) -> Option<(String, String)> {
    None
}

#[cfg(target_os = "macos")]
mod macos {
    use std::ffi::c_void;
    use std::ptr::{NonNull, null};

    use objc2_core_audio::{
        AudioObjectGetPropertyData, AudioObjectGetPropertyDataSize, AudioObjectID,
        AudioObjectPropertyAddress, AudioObjectPropertyScope, AudioObjectPropertySelector,
        kAudioDevicePropertyDeviceUID, kAudioHardwarePropertyProcessObjectList,
        kAudioObjectPropertyElementMain, kAudioObjectPropertyName, kAudioObjectPropertyScopeGlobal,
        kAudioObjectPropertyScopeInput, kAudioObjectSystemObject, kAudioProcessPropertyBundleID,
        kAudioProcessPropertyDevices, kAudioProcessPropertyIsRunningInput,
    };
    use objc2_core_foundation::{CFRetained, CFString};

    use super::Listening;

    fn address(
        selector: AudioObjectPropertySelector,
        scope: AudioObjectPropertyScope,
    ) -> AudioObjectPropertyAddress {
        AudioObjectPropertyAddress {
            mSelector: selector,
            mScope: scope,
            mElement: kAudioObjectPropertyElementMain,
        }
    }

    fn objects(
        of: AudioObjectID,
        selector: AudioObjectPropertySelector,
        scope: AudioObjectPropertyScope,
    ) -> Vec<AudioObjectID> {
        let address = address(selector, scope);
        let mut size = 0;
        // SAFETY: the pointers refer to live locals.
        let status = unsafe {
            AudioObjectGetPropertyDataSize(
                of,
                NonNull::from(&address),
                0,
                null(),
                NonNull::from(&mut size),
            )
        };
        if status != 0 || size == 0 {
            return Vec::new();
        }
        let mut found = vec![0; size as usize / size_of::<AudioObjectID>()];
        let Some(first) = NonNull::new(found.as_mut_ptr().cast::<c_void>()) else {
            return Vec::new();
        };
        // SAFETY: `found` has room for `size` bytes.
        let status = unsafe {
            AudioObjectGetPropertyData(
                of,
                NonNull::from(&address),
                0,
                null(),
                NonNull::from(&mut size),
                first,
            )
        };
        found.truncate(if status == 0 {
            size as usize / size_of::<AudioObjectID>()
        } else {
            0
        });
        found
    }

    /// Read one value whose type is known from the selector.
    fn value<T: Copy>(
        of: AudioObjectID,
        selector: AudioObjectPropertySelector,
        empty: T,
    ) -> Option<T> {
        let address = address(selector, kAudioObjectPropertyScopeGlobal);
        let mut value = empty;
        let mut size = size_of::<T>() as u32;
        // SAFETY: `value` is a live local of the size that is passed.
        let status = unsafe {
            AudioObjectGetPropertyData(
                of,
                NonNull::from(&address),
                0,
                null(),
                NonNull::from(&mut size),
                NonNull::from(&mut value).cast(),
            )
        };
        (status == 0).then_some(value)
    }

    fn text(of: AudioObjectID, selector: AudioObjectPropertySelector) -> Option<String> {
        let string = value::<*mut CFString>(of, selector, std::ptr::null_mut())?;
        // SAFETY: the system returns a string that the caller owns.
        let string = unsafe { CFRetained::from_raw(NonNull::new(string)?) };
        Some(string.to_string())
    }

    pub fn listening() -> Vec<Listening> {
        objects(
            kAudioObjectSystemObject as AudioObjectID,
            kAudioHardwarePropertyProcessObjectList,
            kAudioObjectPropertyScopeGlobal,
        )
        .into_iter()
        .filter(|process| value(*process, kAudioProcessPropertyIsRunningInput, 0u32) == Some(1))
        .filter_map(|process| {
            let microphones = objects(
                process,
                kAudioProcessPropertyDevices,
                kAudioObjectPropertyScopeInput,
            )
            .into_iter()
            .filter_map(|device| {
                Some((
                    text(device, kAudioDevicePropertyDeviceUID)?,
                    text(device, kAudioObjectPropertyName)?,
                ))
            })
            .collect();
            Some(Listening {
                app: text(process, kAudioProcessPropertyBundleID)?,
                microphones,
            })
        })
        .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn listening(app: &str, microphone: &str) -> Listening {
        Listening {
            app: app.into(),
            microphones: vec![(microphone.into(), format!("{microphone} name"))],
        }
    }

    #[test]
    fn finds_a_meeting_app_with_the_wrong_microphone() {
        let chrome = || listening("com.google.Chrome.helper", "built-in");
        let dictation = listening("com.example.dictation", "built-in");
        assert_eq!(
            mistake(&[dictation, chrome()], "virtual"),
            Some(("Google Chrome".into(), "built-in name".into()))
        );
        // Another tab may use the real microphone while the meeting is right.
        let zoom = listening("us.zoom.xos", "virtual");
        assert_eq!(mistake(&[chrome(), zoom], "virtual"), None);
        assert_eq!(mistake(&[], "virtual"), None);
    }
}
