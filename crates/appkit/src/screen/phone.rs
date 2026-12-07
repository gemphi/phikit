//! A phone's start. The app runs on a phone as it does at a desk, with
//! two things set first:
//!
//! * where the person's own files are kept: the app's private folder,
//!   which `PStore::user` finds through `XDG_DATA_HOME`;
//! * on Android, the app's own files (pictures, models), which the
//!   package carries inside itself: they are copied into that folder
//!   once, and `asset()` says where. On iOS they stand in the app's
//!   bundle, beside the program, where a desk finds them too.
//!
//! On Android, `android_main` calls `begin` with the activity before
//! anything else; on iOS, the app's `main` calls `begin` first.

use std::path::PathBuf;
use std::sync::OnceLock;

use futures::channel::oneshot;

/// The activity an Android app is started with.
#[cfg(target_os = "android")]
pub use gpui_platform::gpui_mobile::android::AndroidApp;

/// Where the app's own files were put on this phone, once copied.
static ASSET: OnceLock<PathBuf> = OnceLock::new();

/// The folder the app's own files are in on a phone; none at a desk.
pub fn asset() -> Option<PathBuf> {
    ASSET.get().cloned()
}

/// Keep the person's files in the app's own folder.
#[cfg(any(target_os = "android", target_os = "ios"))]
fn keep_in(folder: &std::path::Path) {
    // SAFETY: called first thing at the start, before gpui or the app
    // starts a thread that reads the environment.
    unsafe { std::env::set_var("XDG_DATA_HOME", folder) };
}

/// The app's cache folder, beside its own (`files`): Android's
/// `Context.getCacheDir`, which the phone empties when it needs room.
#[cfg(target_os = "android")]
const CACHE: &str = "cache";

/// Write what is for a moment (`std::env::temp_dir`) in the app's cache:
/// Android's own place for that, `/data/local/tmp`, is shut to apps.
#[cfg(target_os = "android")]
fn scratch_in(private: &std::path::Path) {
    let cache = private.parent().map(|app| app.join(CACHE)).filter(|cache| cache.is_dir()).unwrap_or_else(|| private.to_path_buf());
    // SAFETY: called first thing at the start, as `keep_in` is.
    unsafe { std::env::set_var("TMPDIR", cache) };
}

/// The folders an Android phone keeps the roots it trusts in, one PEM
/// file each: the system's, and from Android 14 the updatable ones
/// (Conscrypt's), which are read first.
#[cfg(target_os = "android")]
const TRUSTED: &[&str] = &["/apex/com.android.conscrypt/cacerts", "/system/etc/security/cacerts"];

/// Trust what the phone trusts: TLS (`rustls-native-certs`) knows no
/// store on Android, and reads the folders `SSL_CERT_DIR` names.
#[cfg(target_os = "android")]
fn trust() {
    let found: Vec<&str> = TRUSTED.iter().copied().filter(|folder| std::path::Path::new(folder).is_dir()).collect();
    match (std::env::var_os("SSL_CERT_DIR"), found.is_empty()) {
        // SAFETY: called first thing at the start, as `keep_in` is.
        (None, false) => unsafe { std::env::set_var("SSL_CERT_DIR", found.join(":")) },
        _ => {}
    }
}

/// Tell the phone a file was kept where the person's files are, so its
/// own apps (Files) list it now; a desk and iOS list it as it is.
pub fn kept(path: &std::path::Path) {
    #[cfg(target_os = "android")]
    gpui_platform::gpui_mobile::android::app().into_iter().for_each(|app| gpui_platform::gpui_mobile::media::scan(&app, path));
    #[cfg(not(target_os = "android"))]
    let _ = path;
}

/// How far down the screen the system keeps for itself, in pixels: an
/// Android phone's cutout, which the window is laid into
/// (`gpui_mobile/src/inset.rs`); nothing anywhere else.
pub fn inset() -> f32 {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::app().map_or(0.0, |app| gpui_platform::gpui_mobile::inset::top(&app));
    #[cfg(not(target_os = "android"))]
    0.0
}

/// How much of the foot of the screen is taken just now, in pixels: an
/// Android phone's keyboard while it is up, else the system's bar
/// (`gpui_mobile/src/inset.rs`); nothing anywhere else.
pub fn foot() -> f32 {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::app().map_or(0.0, |app| gpui_platform::gpui_mobile::inset::bottom(&app));
    #[cfg(not(target_os = "android"))]
    0.0
}

/// Show the phone's on-screen keyboard while a line takes the keys, and put it away after: on Android through the
/// activity (`gpui_mobile/src/android.rs`), whose keys come back as the window's; at a desk there is a keyboard.
pub fn keyboard(shown: bool) {
    #[cfg(target_os = "android")]
    gpui_platform::gpui_mobile::android::app().into_iter().for_each(|app| gpui_platform::gpui_mobile::android::keyboard(&app, shown));
    #[cfg(not(target_os = "android"))]
    let _ = shown;
}

/// Whether the phone lets the app use what these name, by Android's own
/// names of its permissions (`android.permission.RECORD_AUDIO`), each of
/// which the app's manifest must name too: where one is not granted yet
/// the phone asks the person for all that are not, in one dialog of its
/// own, and the answer holds from the next time (`gpui_mobile/src/permit.rs`).
/// A desk and iOS need no leave here: Windows, macOS and iOS ask by
/// themselves when a device is opened.
pub fn permit(names: &[&str]) -> bool {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::app().is_none_or(|app| gpui_platform::gpui_mobile::permit::leave(&app, names));
    #[cfg(not(target_os = "android"))]
    {
        let _ = names;
        true
    }
}

/// Whether the phone lets the app use what these name already, asking
/// nothing (`permit` asks). A desk and iOS: yes.
pub fn allowed(names: &[&str]) -> bool {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::app().is_none_or(|app| names.iter().all(|name| gpui_platform::gpui_mobile::permit::granted(&app, name)));
    #[cfg(not(target_os = "android"))]
    {
        let _ = names;
        true
    }
}

/// Which Android the phone runs, as its SDK number (33 is Android 13),
/// for a permission that only some Androids know; nothing anywhere else.
pub fn sdk() -> u32 {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::app().map_or(0, |app| app.config().sdk_version().max(0) as u32);
    #[cfg(not(target_os = "android"))]
    0
}

/// Ask the person for a picture taken now with the phone's own camera
/// (Android: `gpui_mobile/src/snap.rs`), answered as gpui's dialog for
/// files answers: the path of the picture's copy in the app's folder,
/// none where they took none. Nothing where there is no camera to open
/// (a desk, iOS as yet): what asked opens the dialog for files instead.
pub fn snap() -> Option<oneshot::Receiver<gpui::Result<Option<Vec<PathBuf>>>>> {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::app().map(|app| {
        let (answer, asked) = oneshot::channel();
        gpui_platform::gpui_mobile::android::snap(&app, answer);
        asked
    });
    #[cfg(not(target_os = "android"))]
    None
}

/// Hand a text to the phone's own sheet for sharing (Android:
/// `ACTION_SEND`, `gpui_mobile/src/share.rs`). `false` where there is
/// none (a desk, iOS as yet): what asked copies it instead.
pub fn share(text: &str) -> bool {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::app().is_some_and(|app| gpui_platform::gpui_mobile::share::send(&app, text));
    #[cfg(not(target_os = "android"))]
    {
        let _ = text;
        false
    }
}

/// Do slow work an app has before its window (reading what it shows over
/// the network): on Android on a thread of its own while the app answers
/// the system, which otherwise calls it "not responding"
/// (`gpui_mobile/src/said.rs`); anywhere else as it is.
pub fn meanwhile<T: Send>(work: impl FnOnce() -> T + Send) -> T {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::said::meanwhile(work);
    #[cfg(not(target_os = "android"))]
    work()
}

/// The root of the phone's shared storage, where the person's own
/// folders stand (`DCIM`, `Download`, `Pictures`); none at a desk,
/// where the system says where their own folder is.
pub fn storage() -> Option<PathBuf> {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::storage();
    #[cfg(not(target_os = "android"))]
    None
}

/// Whether the person has let the app read their pictures, videos and
/// music in the shared storage; a desk needs no leave.
pub fn may_read() -> bool {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::may_read();
    #[cfg(not(target_os = "android"))]
    true
}

/// Have the phone ask the person for that, in the system's own dialog;
/// nothing anywhere else.
pub fn ask_read() {
    #[cfg(target_os = "android")]
    gpui_platform::gpui_mobile::android::ask_read();
}

/// What the phone calls itself, for the name a server shows for this
/// machine; none at a desk, which is named by its settings.
pub fn name() -> Option<String> {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::model();
    #[cfg(not(target_os = "android"))]
    None
}

/// The words an Android app was started with, as a desk's command line
/// gives them: the intent's `args` (`gpui_mobile/src/intent.rs`).
#[cfg(target_os = "android")]
pub fn words(app: &AndroidApp) -> Vec<String> {
    gpui_platform::gpui_mobile::intent::words(app)
}

/// Start on Android: keep the activity for gpui, trust what the phone
/// trusts, keep the person's files in the app's folder, and copy the
/// package's own files there, as `list` (one of them, one path a line)
/// names them, under `folder`.
#[cfg(target_os = "android")]
pub fn begin(app: AndroidApp, list: &str, folder: &str) {
    let private = app.internal_data_path();
    gpui_platform::gpui_mobile::android::begin(app);
    trust();
    let Some(private) = private else { return super::warn("the phone gave the app no folder of its own") };
    keep_in(&private);
    scratch_in(&private);
    let into = private.join(folder);
    match gpui_platform::gpui_mobile::asset::unpack(list, &into) {
        Ok(()) => _ = ASSET.set(into),
        Err(error) => super::warn(&format!("the app's own files could not be copied out of the package: {error}")),
    }
}

/// Start on iOS: keep the person's files in the app's Application
/// Support folder.
#[cfg(target_os = "ios")]
pub fn begin() {
    let support = std::env::var_os("HOME").map(|home| PathBuf::from(home).join("Library").join("Application Support"));
    support.into_iter().for_each(|support| {
        _ = std::fs::create_dir_all(&support);
        keep_in(&support);
    });
}
