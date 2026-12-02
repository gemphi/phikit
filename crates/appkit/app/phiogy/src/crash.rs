//! Phiogy's crashes: what breaks from now on is kept in the person's
//! folder (appkit's `PCrash`), and what broke before is sent to Phiora as
//! the window opens, on a thread of its own so the window is not held.
//! Phiora adds who is signed in and hands it to Phione. A report sent is
//! kept beside the others; one Phiora did not take waits for the next time.
//! What the newest waiting report said is handed back, so the window can
//! say Phiogy closed by itself last time (`part::crash`).

use std::path::PathBuf;

use appkit::service::{PCrash, PStore, PTable};

use crate::data;
use crate::phiora::Phiora;

/// Catch what breaks, as the app `key`, and send what waits. What the newest waiting report said, each fact at its
/// shelf path (`part::crash::FACT`); nothing when no report waited.
pub fn begin(key: &str, store: Option<&PStore>, phiora: Option<&Phiora>) -> Vec<(String, String)> {
    let Some(store) = store else { return Vec::new() };
    let folder = PathBuf::from(store.path());
    PCrash::begin(key, env!("CARGO_PKG_VERSION"), &folder);
    let waiting = PCrash::waiting(&folder);
    let said = waiting.iter().max().map(|newest| facts(newest)).unwrap_or_default();
    #[cfg(not(target_family = "wasm"))]
    if let Some(phiora) = phiora.cloned() {
        let path = PTable::read(data::PHIORA).get("crash").to_string();
        std::thread::spawn(move || {
            for report in waiting {
                let Ok(text) = std::fs::read_to_string(&report) else { continue };
                match phiora.said(&path, &text) {
                    Some((true, _)) => _ = PCrash::sent(&report),
                    _ => break,
                }
            }
        });
    }
    #[cfg(target_family = "wasm")]
    let _ = (phiora, waiting);
    said
}

/// What a report held, by the shelf paths the window reads: what broke, where, the version and how many steps.
fn facts(report: &PathBuf) -> Vec<(String, String)> {
    let Some(report) = std::fs::read_to_string(report).ok().and_then(|text| serde_json::from_str::<serde_json::Value>(&text).ok()) else { return Vec::new() };
    let word = |name: &str| report[name].as_str().unwrap_or_default().to_string();
    let steps = report["steps"].as_array().map_or(0, Vec::len);
    let [what, place, version, count] = crate::part::crash::FACT.map(|(path, _)| path.to_string());
    vec![(what, word("what")), (place, word("where")), (version, word("version")), (count, steps.to_string())]
}
