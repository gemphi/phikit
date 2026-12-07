//! A screen this caller shares: one of the system's screens or one of
//! its windows, taken by the library's own capturer, the one a browser
//! shares a screen with. Which, how many pictures of it a second and
//! how many lines high it is sent at most are chosen in the call; until
//! then they are `data/peer.tsv`'s: its screen of that number, as large
//! as it is. It is taken only while it is shared.
//!
//! The capturer lives on a thread of its own, which asks it for a
//! picture at a time. Each is sent at the screen's own size, under a
//! stream of its own so the other end can tell it from a camera, and a
//! smaller copy is shown in the window. Nothing is kept.

use std::sync::Arc;
#[cfg(not(target_os = "android"))]
use std::sync::Mutex;
#[cfg(not(target_os = "android"))]
use std::sync::atomic::{AtomicBool, Ordering};
#[cfg(not(target_os = "android"))]
use std::time::Duration;

#[cfg(not(target_os = "android"))]
use libwebrtc::desktop_capturer::{CaptureError, DesktopCaptureSourceType, DesktopCapturer, DesktopCapturerOptions, DesktopFrame};
#[cfg(not(target_os = "android"))]
use libwebrtc::native::yuv_helper;
#[cfg(not(target_os = "android"))]
use libwebrtc::peer_connection_factory::native::PeerConnectionFactoryExt;
#[cfg(not(target_os = "android"))]
use libwebrtc::video_frame::{I420Buffer, VideoBuffer, VideoFrame, VideoRotation};
#[cfg(not(target_os = "android"))]
use libwebrtc::video_source::VideoResolution;
#[cfg(not(target_os = "android"))]
use libwebrtc::video_source::native::NativeVideoSource;
use libwebrtc::video_track::RtcVideoTrack;

#[cfg(not(target_os = "android"))]
use super::ear::bytes;
use super::link::Kit;
#[cfg(not(target_os = "android"))]
use super::sent::{Slot, film};
use super::sent::Hold;
#[cfg(not(target_os = "android"))]
use crate::board::lock;

/// A phone shares no screen: the library's capturer is a desk's.
#[cfg(target_os = "android")]
pub fn open(kit: &Arc<Kit>) -> Result<(Hold, RtcVideoTrack), String> {
    Err(kit.set.word("none").to_string())
}

/// A picture of the screen as the library sends it.
#[cfg(not(target_os = "android"))]
fn frame(taken: &DesktopFrame) -> Option<I420Buffer> {
    let (width, height) = (u32::try_from(taken.width()).ok()?, u32::try_from(taken.height()).ok()?);
    let mut buffer = I420Buffer::new(width, height);
    let (stride_y, stride_u, stride_v) = buffer.strides();
    let (y, u, v) = buffer.data_mut();
    yuv_helper::argb_to_i420(taken.data(), taken.stride(), y, stride_y, u, stride_u, v, stride_v, width as i32, height as i32);
    Some(buffer)
}

/// The screen's thread: find the screen, say how that went, and take a
/// picture of it at a time until told to stop.
#[cfg(not(target_os = "android"))]
fn take(kit: Arc<Kit>, went: std::sync::mpsc::Sender<Result<NativeVideoSource, String>>, stop: Arc<AtomicBool>, name: String) {
    let set = &kit.set;
    // What sends pictures is made inside the engine's runtime.
    let _inside = kit.handle.enter();
    // The system's own capturer asks for its services on this thread.
    #[cfg(target_os = "windows")]
    unsafe {
        _ = windows::Win32::System::Com::CoInitializeEx(None, windows::Win32::System::Com::COINIT_MULTITHREADED);
    }
    let chosen = |row: &str| Some(kit.state.chose(set.word(row))).filter(|chosen| !chosen.is_empty());
    let picked = chosen("pick.scene").and_then(|chosen| super::gear::screen(set, &chosen));
    let mut option = DesktopCapturerOptions::new(picked.map_or(DesktopCaptureSourceType::Screen, |(kind, _)| kind));
    option.set_include_cursor(true);
    let capturer = DesktopCapturer::new(option).ok_or_else(|| set.word("scene.none").to_string());
    let found = capturer.and_then(|capturer| {
        let mut list = capturer.get_source_list();
        let pick = (set.count("scene.pick") as usize).min(list.len().saturating_sub(1));
        // The one chosen, while the system still has it; else the table's.
        let pick = picked.and_then(|(_, id)| list.iter().position(|source| source.id() == id)).unwrap_or(pick);
        (!list.is_empty()).then(|| (capturer, list.swap_remove(pick))).ok_or_else(|| set.word("none").to_string())
    });
    let frame_rate = chosen("pick.frame").and_then(|chosen| chosen.parse::<f32>().ok()).unwrap_or(set.count("scene.frame"));
    let most = chosen("pick.size").and_then(|chosen| chosen.parse::<f32>().ok()).filter(|most| *most > 0.0);
    let (mut capturer, screen) = match found {
        Ok(found) => found,
        Err(why) => {
            _ = went.send(Err(why));
            return;
        }
    };
    // What sends the pictures is made once the first has said how large
    // the screen is: until then a picture only says its size.
    let sender: Arc<Mutex<Option<NativeVideoSource>>> = Arc::default();
    let (sized, size) = std::sync::mpsc::channel();
    let (shown, film, wide, held) = (name, kit.film.clone(), set.count("scene.show").max(1.0), Arc::clone(&sender));
    capturer.start_capture(Some(screen), move |taken: Result<DesktopFrame, CaptureError>| {
        let Some(mut buffer) = taken.ok().as_ref().and_then(frame) else { return };
        // A screen higher than was chosen is sent smaller, as it stands.
        let fall = most.map_or(1.0, |most| (most / buffer.height() as f32).min(1.0));
        if fall < 1.0 {
            buffer = buffer.scale((buffer.width() as f32 * fall) as i32, (buffer.height() as f32 * fall) as i32);
        }
        let Some(source) = lock(&held).clone() else {
            _ = sized.send((buffer.width(), buffer.height()));
            return;
        };
        // The copy the window shows is no wider than the table says.
        let (width, height) = (buffer.width() as f32, buffer.height() as f32);
        let share = (wide / width).min(1.0);
        let small = buffer.scale((width * share) as i32, (height * share) as i32);
        film.show(&shown, small.width(), small.height(), bytes(&small));
        source.capture_frame(&VideoFrame { rotation: VideoRotation::VideoRotation0, timestamp_us: 0, buffer });
    });
    let wait = Duration::from_millis((1000.0 / frame_rate.max(1.0)) as u64);
    let first = (0..set.count("scene.try") as u32).find_map(|_| {
        capturer.capture_frame();
        size.recv_timeout(wait).ok()
    });
    let source = first.map(|(width, height)| NativeVideoSource::new(VideoResolution { width, height }, true));
    lock(&sender).clone_from(&source);
    _ = went.send(source.ok_or_else(|| set.word("scene.none").to_string()));
    while lock(&sender).is_some() && !stop.load(Ordering::SeqCst) {
        capturer.capture_frame();
        std::thread::sleep(wait);
    }
}

/// Share a screen: what keeps it shared, and its track. `Err` where
/// the system has no screen to give.
#[cfg(not(target_os = "android"))]
pub fn open(kit: &Arc<Kit>) -> Result<(Hold, RtcVideoTrack), String> {
    let set = &kit.set;
    let name = film(set, set.word("film.own"), set.word(Slot::Scene.stream()));
    let (went, how) = std::sync::mpsc::channel();
    let stop = Arc::new(AtomicBool::new(false));
    let (inside, flag, shown) = (Arc::clone(kit), Arc::clone(&stop), name.clone());
    let thread = std::thread::Builder::new().spawn(move || take(inside, went, flag, shown)).map_err(|error| error.to_string())?;
    let hold = Hold::thread(stop, thread).shown(&kit.film, name);
    let source = how.recv().map_err(|error| error.to_string())??;
    Ok((hold, kit.factory.create_video_track(set.word(Slot::Scene.track()), source)))
}
