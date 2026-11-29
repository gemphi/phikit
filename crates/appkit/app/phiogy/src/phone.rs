//! Open Phiogy on a phone. It is the same app as at a desk: with no
//! words it reads the site from the app's server and is on the server's
//! line, as a copy on another machine is. appkit's screen picks the
//! phone's window and renderer from the target.
//!
//! * Android starts the package's library at `android_main`, on a
//!   thread of its own (`android/build.ps1` builds the package).
//! * iOS starts at the app's `main` (`apple/main.m`), which calls
//!   `phiogy_main` (`apple/build.sh` builds the app on a Mac).

use appkit::screen::phone;

/// Android's start: the activity is kept for gpui, Phiogy's own files
/// are copied out of the package (`data/app.tsv` names the list of them
/// and the folder they go in), then Phiogy runs, with the words it was
/// started with as a desk's command line would give them (`adb shell am
/// start ... --es args "--local --demo <id>"`; RUN.md).
#[cfg(target_os = "android")]
#[unsafe(no_mangle)]
fn android_main(app: phone::AndroidApp) {
    let own = appkit::service::PTable::read(crate::data::APP);
    let word = phone::words(&app);
    phone::begin(app, own.get("phone.list"), own.get("phone.asset"));
    crate::run(&word);
}

/// iOS's start, called by the app's `main`.
#[cfg(target_os = "ios")]
#[unsafe(no_mangle)]
pub extern "C" fn phiogy_main() {
    phone::begin();
    crate::run(&[]);
}
