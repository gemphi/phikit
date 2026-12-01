//! Phiogy's crashes: what breaks from now on is kept in the person's
//! folder (appkit's `PCrash`), and what broke before is sent to Phiora as
//! the window opens, on a thread of its own so the window is not held.
//! Phiora adds who is signed in and hands it to Phione. A report sent is
//! kept beside the others; one Phiora did not take waits for the next time.

use std::path::PathBuf;

use appkit::service::{PCrash, PStore, PTable};

use crate::data;
use crate::phiora::Phiora;

/// Catch what breaks, as the app `key`, and send what waits.
pub fn begin(key: &str, store: Option<&PStore>, phiora: Option<&Phiora>) {
    let Some(store) = store else { return };
    let folder = PathBuf::from(store.path());
    PCrash::begin(key, env!("CARGO_PKG_VERSION"), &folder);
    #[cfg(not(target_family = "wasm"))]
    if let Some(phiora) = phiora.cloned() {
        let path = PTable::read(data::PHIORA).get("crash").to_string();
        std::thread::spawn(move || {
            for report in PCrash::waiting(&folder) {
                let Ok(text) = std::fs::read_to_string(&report) else { continue };
                match phiora.said(&path, &text) {
                    Some((true, _)) => _ = PCrash::sent(&report),
                    _ => break,
                }
            }
        });
    }
    #[cfg(target_family = "wasm")]
    let _ = phiora;
}
