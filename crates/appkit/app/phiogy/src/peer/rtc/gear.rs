//! What a person chooses in a call, and what the system offers to
//! choose from: its microphones and sound outs (`cpal`), its cameras
//! (Windows' Media Foundation), and the screens and windows the
//! library's capturer can share. A choice is kept for the call it is
//! made in, over the peer table's own row, and what it feeds is opened
//! again at once where it is open: the microphone, the sound out, the
//! camera, the screen shared. Nothing is kept past the call.

use cpal::traits::{DeviceTrait, HostTrait};
#[cfg(not(target_os = "android"))]
use libwebrtc::desktop_capturer::{DesktopCaptureSourceType, DesktopCapturer, DesktopCapturerOptions};

use super::{Rtc, Set, speaker};
use crate::board::lock;
use crate::peer::engine::{Engine, Gear};

/// The device of that name among those listed; the default where none
/// is named or none has that name.
pub fn device(list: Option<impl Iterator<Item = cpal::Device>>, name: &str, default: Option<cpal::Device>) -> Option<cpal::Device> {
    let named = list.and_then(|mut list| list.find(|device| !name.is_empty() && device.name().is_ok_and(|own| own == name)));
    named.or(default)
}

/// A choice of a screen: whether it is a window, and its number as the
/// system gives it. `None` for a choice that is no such thing.
#[cfg(not(target_os = "android"))]
pub fn screen(set: &Set, chosen: &str) -> Option<(DesktopCaptureSourceType, u64)> {
    let (kind, id) = chosen.split_once(set.word("scene.apart"))?;
    let kind = match kind {
        kind if kind == set.word("scene.window") => DesktopCaptureSourceType::Window,
        kind if kind == set.word("scene.screen") => DesktopCaptureSourceType::Screen,
        _ => return None,
    };
    Some((kind, id.parse().ok()?))
}

/// The screens, or the windows, the capturer can share: each its
/// choice and what a person reads, its title or what the peer table
/// calls one with none.
#[cfg(not(target_os = "android"))]
fn shared(set: &Set, kind: DesktopCaptureSourceType, word: &str) -> Vec<(String, String)> {
    let Some(capturer) = DesktopCapturer::new(DesktopCapturerOptions::new(kind)) else { return Vec::new() };
    let list = capturer.get_source_list().into_iter().enumerate();
    let one = |(index, source): (usize, libwebrtc::desktop_capturer::CaptureSource)| {
        let said = match source.title() {
            title if title.trim().is_empty() => set.word(&format!("{word}.said")).replace("{n}", &(index + 1).to_string()),
            title => title,
        };
        (format!("{}{}{}", set.word(word), set.word("scene.apart"), source.id()), said)
    };
    list.map(one).collect()
}

/// What the system offers now, a row of the peer table at a time, after
/// what every engine offers (`data/gear.tsv`).
pub fn survey(set: &Set) -> Vec<Gear> {
    // The system's capturer and cameras ask for its services on this thread.
    #[cfg(target_os = "windows")]
    unsafe {
        _ = windows::Win32::System::Com::CoInitializeEx(None, windows::Win32::System::Com::COINIT_MULTITHREADED);
    }
    let host = cpal::default_host();
    let named = |list: Option<Vec<cpal::Device>>| list.unwrap_or_default().iter().filter_map(|device| device.name().ok()).map(|name| (name.clone(), name)).collect::<Vec<_>>();
    let mic = named(host.input_devices().ok().map(Iterator::collect));
    let out = named(host.output_devices().ok().map(Iterator::collect));
    let camera = super::camera::list().into_iter().map(|name| (name.clone(), name)).collect();
    // A phone shares no screen: the library's capturer is a desk's.
    #[cfg(not(target_os = "android"))]
    let scene = [shared(set, DesktopCaptureSourceType::Screen, "scene.screen"), shared(set, DesktopCaptureSourceType::Window, "scene.window")].concat();
    #[cfg(target_os = "android")]
    let scene = Vec::new();
    let system = [("pick.mic", mic), ("pick.speaker", out), ("pick.camera", camera), ("pick.scene", scene)];
    let system = system.into_iter().map(|(row, list)| Gear { row: set.word(row).to_string(), list });
    crate::peer::offered(&["all"]).into_iter().chain(system).collect()
}

impl Rtc {
    /// Keep a choice for this call, and open again what it feeds where
    /// that is open now.
    pub(super) fn chosen(&mut self, row: &str, value: &str) {
        lock(&self.kit.state.own).keep(row, value);
        let set = self.kit.set.clone();
        let is = |name: &str| row == set.word(name);
        let real = set.real();
        match row {
            _ if is("pick.mic") && real && self.mic.is_some() => {
                self.listen(false);
                self.listen(true);
            }
            _ if is("pick.speaker") && real => {
                let opened = speaker::Speaker::open(&set, value, self.kit.mixer.clone());
                self.kit.state.fault(set.word("fault.speaker"), opened.as_ref().err());
                // The sound out that was is let go only once another plays.
                if let Ok((speaker, _)) = opened {
                    self.speaker = Some(speaker);
                }
            }
            _ if is("pick.camera") && self.camera.is_some() => self.camera(true),
            _ if (is("pick.scene") || is("pick.frame") || is("pick.size")) && self.scene.is_some() => self.share(true),
            _ => {}
        }
    }
}
