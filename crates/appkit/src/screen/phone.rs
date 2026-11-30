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

/// How much of the screen the system keeps for itself, in pixels, at the
/// top and at the foot: an Android phone's cutout and the bar its
/// gestures are made on, which the window is laid over
/// (`gpui_mobile/src/inset.rs`); nothing anywhere else.
pub fn inset() -> (f32, f32) {
    #[cfg(target_os = "android")]
    return gpui_platform::gpui_mobile::android::app().map_or((0.0, 0.0), |app| gpui_platform::gpui_mobile::inset::kept(&app));
    #[cfg(not(target_os = "android"))]
    (0.0, 0.0)
}

/// Show the phone's own keyboard while a field takes the keys, and put it
/// away when none does (`PSheet::typing`); a desk has its keys already.
/// The activity's own view takes it (`gpui_mobile/src/keys.rs`).
pub fn keyboard(shown: bool) {
    #[cfg(target_os = "android")]
    gpui_platform::gpui_mobile::android::app().into_iter().for_each(|app| gpui_platform::gpui_mobile::keys::keyboard(&app, shown));
    #[cfg(not(target_os = "android"))]
    let _ = shown;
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
