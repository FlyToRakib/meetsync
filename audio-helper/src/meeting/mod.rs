//! Capture what the computer plays, except MeetSync's own sound.

#[cfg(target_os = "macos")]
mod macos;
#[cfg(target_os = "macos")]
pub use macos::open;

#[cfg(windows)]
mod windows;
#[cfg(windows)]
pub use windows::open;

#[cfg(not(any(target_os = "macos", windows)))]
pub fn open(_: impl Fn(String) + Send + 'static) -> Result<crate::input::Source, String> {
    Err("not supported on this system".into())
}
