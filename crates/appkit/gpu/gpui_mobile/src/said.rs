//! What an Android activity says: its window came or went, it was
//! resized, the app came to the front or left it, the system turned dark
//! or light, the app ends. The host's loop polls for it (`android.rs`).
//!
//! An app may have slow work to do before that loop begins (reading what
//! it shows over the network). Android waits a few seconds for the app to
//! answer what it says, and calls an app that does not "not responding".
//! So that work is done on a thread of its own (`meanwhile`), and the
//! app's own thread answers the activity the while: what was said is
//! kept, and the loop hears it first when it begins.

use std::sync::Mutex;
use std::time::Duration;

use android_activity::{AndroidApp, MainEvent, PollEvent};

/// What the activity said, kept until the poll is over and then done.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Said {
    Window,
    Gone,
    Resized,
    Front(bool),
    Dark,
    End,
}

/// What was said while the app was still starting.
static KEPT: Mutex<Vec<Said>> = Mutex::new(Vec::new());

/// What one poll said, waiting at most so long, in order.
pub(crate) fn poll(app: &AndroidApp, wait: Duration) -> Vec<Said> {
    let mut said = Vec::new();
    app.poll_events(Some(wait), |event| match event {
        PollEvent::Main(MainEvent::InitWindow { .. }) => said.push(Said::Window),
        PollEvent::Main(MainEvent::TerminateWindow { .. }) => said.push(Said::Gone),
        PollEvent::Main(MainEvent::WindowResized { .. } | MainEvent::ContentRectChanged { .. } | MainEvent::RedrawNeeded { .. }) => said.push(Said::Resized),
        PollEvent::Main(MainEvent::ConfigChanged { .. }) => said.extend([Said::Resized, Said::Dark]),
        PollEvent::Main(MainEvent::GainedFocus) => said.push(Said::Front(true)),
        PollEvent::Main(MainEvent::LostFocus) => said.push(Said::Front(false)),
        PollEvent::Main(MainEvent::Destroy) => said.push(Said::End),
        _ => {}
    });
    said
}

/// What was said while the app was starting, once: the loop's first poll
/// takes it.
pub(crate) fn kept() -> Vec<Said> {
    KEPT.lock().map(|mut kept| std::mem::take(&mut *kept)).unwrap_or_default()
}

/// Do slow work while the app starts, answering the activity the while:
/// on a thread of its own, and what the activity says is kept for the
/// loop. Its result, once done. Called anywhere but on Android's app
/// thread before gpui runs, it is the work done as it is.
pub fn meanwhile<T: Send>(work: impl FnOnce() -> T + Send) -> T {
    let Some(app) = crate::android::app() else { return work() };
    std::thread::scope(|scope| {
        let doing = scope.spawn(work);
        while !doing.is_finished() {
            let said = poll(&app, crate::android::FRAME);
            KEPT.lock().into_iter().for_each(|mut kept| kept.extend(said.iter().copied()));
        }
        doing.join().unwrap_or_else(|panic| std::panic::resume_unwind(panic))
    })
}
