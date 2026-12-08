//! Android's host. The app is a NativeActivity: `android-activity` runs
//! the app's `android_main` on a thread of its own, which is gpui's main
//! thread here, and that thread polls the activity for what happened.
//! `android_main` hands its `AndroidApp` to `begin` before gpui starts.
//!
//! Each turn of the loop: what the activity said (the window came or
//! went, it was resized, the app came to the front or left it), then the
//! main thread's queue, then the touches and the keys, then a frame. The
//! loop waits a frame's time at most, so an app that moves is drawn as
//! often as the screen shows it; one that is still draws nothing.

use std::cell::RefCell;
use std::path::PathBuf;
use std::sync::{Arc, RwLock};
use std::time::Duration;

use android_activity::input::{InputEvent, KeyAction, KeyMapChar, Keycode, MotionAction, MotionEvent};
pub use android_activity::AndroidApp;
use android_activity::InputStatus;
use gpui::{DevicePixels, Size, px};
use ndk::configuration::UiModeNight;
use ndk::native_window::NativeWindow;
use raw_window_handle::{AndroidDisplayHandle, HasWindowHandle, RawDisplayHandle};

use crate::dispatcher::Wake;
use crate::host::{Ground, Host, Surface};
use crate::said::{self, Said};
use crate::shown::Shown;
use crate::touch::Phase;

/// The activity `android_main` was given: the one now, never one the system ended (it may start another in the same
/// process, whose `android_main` hands it over again).
static APP: RwLock<Option<AndroidApp>> = RwLock::new(None);

/// How long the loop waits for the activity at most: a frame.
pub(crate) const FRAME: Duration = Duration::from_millis(16);
/// The density Android counts a point at: 160 dots an inch is one.
const POINT: f32 = 160.0;
/// The folder of the phone's shared storage that downloads go in, as
/// Android names it (`Environment.DIRECTORY_DOWNLOADS`); and the folder
/// the app's own part of that storage stands under.
const DOWNLOAD: &str = "Download";
/// Where Android keeps its fonts.
const FONTS: &str = "/system/fonts";

unsafe extern "C" {
    /// The C library's ending of the process at once, with none of its teardown (`AndroidHost::end`).
    fn _exit(status: i32) -> !;
}
const SHARED: &str = "Android";
/// The folder of the app's own that the files chosen are copied into.
const CHOSEN: &str = "chosen";

/// Keep the activity, before gpui starts: `android_main` calls this first.
pub fn begin(app: AndroidApp) {
    _ = APP.write().map(|mut kept| *kept = Some(app));
}

/// The activity `begin` kept, for what asks Java for something.
pub fn app() -> Option<AndroidApp> {
    APP.read().ok().and_then(|kept| kept.clone())
}

/// The root of the phone's shared storage, where the person's own folders stand (`DCIM`, `Download`,
/// `Pictures`): the app's own part of it is `<storage>/Android/data/<package>/files`, and the root
/// stands over `Android`. None before the activity came.
pub fn storage() -> Option<PathBuf> {
    let own = app()?.external_data_path()?;
    let shared = own.ancestors().find(|folder| folder.file_name().is_some_and(|name| name == SHARED))?;
    Some(shared.parent()?.to_path_buf())
}

/// Whether the person has let the app read their pictures, videos and music there (`permit.rs`).
pub fn may_read() -> bool {
    app().is_some_and(|app| crate::permit::storage(&app))
}

/// Have the system ask them for it, in its own dialog.
pub fn ask_read() {
    app().into_iter().for_each(|app| crate::permit::ask_storage(&app));
}

/// What the phone calls itself (`android.os.Build.MODEL`): the name the team's server shows for
/// this machine.
pub fn model() -> Option<String> {
    let app = app()?;
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let said = vm.attach_current_thread(|env| -> jni::errors::Result<String> {
        let model = env.get_static_field(jni::jni_str!("android/os/Build"), jni::jni_str!("MODEL"), jni::jni_sig!("Ljava/lang/String;"))?.l()?;
        env.cast_local::<jni::objects::JString>(model)?.try_to_string(env)
    });
    said.inspect_err(|error| log::warn!("the phone's name could not be read: {error:?}")).ok().filter(|name| !name.is_empty())
}

/// Show the on-screen keyboard, or put it away; what is typed on it comes as the window's keys. It is put away however
/// it was shown: once the person typed on it, Android counts it as theirs, and an implicit hide would leave it up.
pub fn keyboard(app: &AndroidApp, shown: bool) {
    match shown {
        true => app.show_soft_input(true),
        false => app.hide_soft_input(false),
    }
}

pub struct AndroidHost {
    app: AndroidApp,
    /// The window drawn on, held while the activity has one.
    window: RefCell<Option<NativeWindow>>,
}

impl AndroidHost {
    /// The host on the activity `begin` kept. Without one, gpui was
    /// started on Android from somewhere other than `android_main`.
    pub fn new() -> Self {
        let app = app().expect("android_main must call gpui_mobile::android::begin before gpui starts");
        Self { app, window: RefCell::new(None) }
    }

    fn scale(&self) -> f32 {
        self.app.config().density().map_or(1.0, |dots| dots as f32 / POINT)
    }

    /// What one poll said, in order, after what was said while the app
    /// was still starting (`said::meanwhile`).
    fn poll(&self) -> Vec<Said> {
        let mut said = said::kept();
        said.extend(said::poll(&self.app, FRAME));
        said
    }

    /// The touches and keys that came, to the window shown.
    fn input(&self, shown: &Shown) {
        let Ok(mut events) = self.app.input_events_iter() else { return };
        while events.next(|event| match event {
            InputEvent::MotionEvent(motion) => self.touch(shown, motion),
            InputEvent::KeyEvent(key) if key.action() == KeyAction::Down => self.key(shown, key.device_id(), key.key_code(), key.meta_state()),
            _ => InputStatus::Unhandled,
        }) {}
    }

    fn touch(&self, shown: &Shown, motion: &MotionEvent) -> InputStatus {
        let scale = self.scale();
        let pointer = motion.pointer_at_index(motion.pointer_index());
        let at = gpui::Point { x: px(pointer.x() / scale), y: px(pointer.y() / scale) };
        let id = pointer.pointer_id() as u64;
        let phase = match motion.action() {
            MotionAction::Down | MotionAction::PointerDown => Phase::Down,
            MotionAction::Up | MotionAction::PointerUp => Phase::Up,
            MotionAction::Cancel => Phase::Cancel,
            MotionAction::Move => {
                // A move says where every finger is: each is told.
                motion.pointers().for_each(|pointer| shown.feel(pointer.pointer_id() as u64, Phase::Move, gpui::Point { x: px(pointer.x() / scale), y: px(pointer.y() / scale) }));
                return InputStatus::Handled;
            }
            _ => return InputStatus::Unhandled,
        };
        shown.feel(id, phase, at);
        InputStatus::Handled
    }

    /// A key, by the names gpui's keys have; a letter as the text it writes.
    fn key(&self, shown: &Shown, device: i32, code: Keycode, meta: android_activity::input::MetaState) -> InputStatus {
        let named = match code {
            Keycode::Del => Some("backspace"),
            Keycode::ForwardDel => Some("delete"),
            Keycode::Enter => Some("enter"),
            Keycode::Tab => Some("tab"),
            Keycode::Escape => Some("escape"),
            Keycode::DpadLeft => Some("left"),
            Keycode::DpadRight => Some("right"),
            Keycode::DpadUp => Some("up"),
            Keycode::DpadDown => Some("down"),
            Keycode::MoveHome => Some("home"),
            Keycode::MoveEnd => Some("end"),
            // Back is the system's: it leaves the app.
            Keycode::Back => return InputStatus::Unhandled,
            _ => None,
        };
        let typed = || match self.app.device_key_character_map(device).ok()?.get(code, meta).ok()? {
            KeyMapChar::Unicode(letter) => Some(letter),
            _ => None,
        };
        match (named, typed()) {
            (Some(name), _) => shown.key(name, None),
            (None, Some(letter)) => shown.key(&letter.to_string(), Some(letter.to_string())),
            (None, None) => return InputStatus::Unhandled,
        }
        InputStatus::Handled
    }
}

impl Host for AndroidHost {
    fn wake(&self) -> Wake {
        let waker = self.app.create_waker();
        Arc::new(move || waker.wake())
    }

    fn run(&self, ground: Ground, launch: Box<dyn FnOnce()>) {
        let mut launch = Some(launch);
        loop {
            let said = self.poll();
            for one in &said {
                let shown = ground.shown();
                match (one, shown) {
                    // The first window launches the app; a later one is
                    // the surface given back after the app was away.
                    (Said::Window, shown) => match (launch.take(), shown, self.surface()) {
                        (Some(launch), _, _) => launch(),
                        (None, Some(shown), Some((surface, scale))) => shown.gained(surface, scale),
                        _ => {}
                    },
                    (Said::Gone, shown) => {
                        shown.into_iter().for_each(|shown| shown.lost());
                        self.window.borrow_mut().take();
                    }
                    (Said::Resized, Some(shown)) => self.surface().into_iter().for_each(|(surface, scale)| shown.resized(surface.size, scale)),
                    (Said::Front(front), Some(shown)) => shown.active(*front),
                    (Said::Dark, Some(shown)) => shown.appearance(),
                    (Said::End, _) => return,
                    _ => {}
                }
            }
            ground.dispatcher.drain();
            ground.shown().into_iter().for_each(|shown| {
                self.input(&shown);
                shown.frame();
            });
        }
    }

    fn surface(&self) -> Option<(Surface, f32)> {
        let window = self.app.native_window()?;
        let handle = window.window_handle().ok()?.as_raw();
        let size = Size { width: DevicePixels(window.width()), height: DevicePixels(window.height()) };
        *self.window.borrow_mut() = Some(window);
        Some((Surface { window: handle, display: RawDisplayHandle::Android(AndroidDisplayHandle::new()), size }, self.scale()))
    }

    fn dark(&self) -> bool {
        self.app.config().ui_mode_night() == UiModeNight::Yes
    }

    fn pasted(&self) -> Option<String> {
        crate::clip::pasted(&self.app)
    }

    fn copy(&self, text: &str) {
        crate::clip::copy(&self.app, text);
    }

    /// Android ends the activity (Back, a change the app does not take itself, or memory) and may start another in
    /// this same process. Ending the process instead, the system starts it afresh for the next one: the person's
    /// documents and session are on disk, and nothing of the old app runs on.
    ///
    /// It ends at once (`_exit`): `exit` would first run the system libraries' own teardown, and the graphics
    /// library's (EGL) takes a lock it has already destroyed, so every ending was a crash (SIGABRT, seen on the
    /// emulator 8 December 2026). Nothing of the app's is lost by it: Rust runs no destructors on `exit` either, and
    /// what the app keeps it has already written.
    fn end(&self) {
        // SAFETY: `_exit` ends the process at once; nothing runs after it.
        unsafe { _exit(0) }
    }

    fn keyboard(&self, shown: bool) {
        keyboard(&self.app, shown);
    }

    fn folder(&self) -> Option<PathBuf> {
        self.app.internal_data_path()
    }

    fn fonts(&self) -> Vec<PathBuf> {
        vec![PathBuf::from(FONTS)]
    }

    /// The shared Download folder, under the shared storage's root.
    fn kept(&self) -> Option<PathBuf> {
        Some(storage()?.join(DOWNLOAD))
    }

    /// The picker of documents (`pick.rs`); each file chosen is copied
    /// into the app's own folder, where it stays for the stream to show.
    fn choose(&self, many: bool, answer: crate::chosen::Answer) {
        let Some(folder) = self.app.internal_data_path() else {
            _ = answer.send(Ok(None));
            return;
        };
        crate::chosen::wait(answer, folder.join(CHOSEN));
        crate::pick::ask(&self.app, many);
    }
}

impl Default for AndroidHost {
    fn default() -> Self {
        Self::new()
    }
}

