//! A file of the app's server kept near: what was fetched once is kept
//! in this machine's scratch folder (a phone's own cache) and read from
//! there the next time, while a fresh copy is fetched behind it for the
//! time after. A phone opens on what it had, not on a download of the
//! rooms' 7 MB.

use std::collections::HashSet;
use std::path::PathBuf;
use std::sync::{Mutex, OnceLock};

use appkit::service::PTable;

use crate::data;

/// The addresses fetched behind their copies in this run: each once.
static FRESHENED: OnceLock<Mutex<HashSet<String>>> = OnceLock::new();

/// Where the copy of an address is kept: in the folder `data/app.tsv`
/// names (`site.near`), by a name made of the address.
pub(crate) fn copy(from: &str) -> PathBuf {
    let name: String = from.chars().map(|c| match c.is_ascii_alphanumeric() || c == '.' {
        true => c,
        false => '_',
    }).collect();
    std::env::temp_dir().join(PTable::read(data::APP).get("site.near")).join(name)
}

/// The address fetched now, as text, asked as that session.
fn fetched(from: &str, cookie: &str) -> Option<String> {
    crate::net::fetch_as(from, cookie).and_then(|bytes| String::from_utf8(bytes).ok())
}

/// Keep text as the copy of an address: written beside it and moved
/// over, so a read never meets half a file.
fn keep(from: &str, text: &str) {
    let to = copy(from);
    let part = to.with_extension("part");
    let folder = to.parent().map(std::fs::create_dir_all);
    if folder.is_some_and(|made| made.is_ok()) && std::fs::write(&part, text).is_ok() {
        _ = std::fs::rename(&part, &to);
    }
}

/// A fresh copy of the address fetched behind the one read, once a run.
fn freshen(from: &str, cookie: &str) {
    let first = FRESHENED.get_or_init(Mutex::default).lock().is_ok_and(|mut done| done.insert(from.to_string()));
    #[cfg(not(target_family = "wasm"))]
    if first {
        let (address, cookie) = (from.to_string(), cookie.to_string());
        std::thread::spawn(move || fetched(&address, &cookie).into_iter().for_each(|text| keep(&address, &text)));
    }
    #[cfg(target_family = "wasm")]
    let _ = (first, cookie);
}

/// A file of the app's server, asked as a session (a members' app gives
/// its files only to people who are in): the copy kept near, with a
/// fresh one fetched behind it; where none is kept yet, fetched now and
/// kept. A copy is kept only where it was given: a refusal keeps nothing.
pub fn read(from: &str, cookie: &str) -> Option<String> {
    match std::fs::read_to_string(copy(from)) {
        Ok(kept) => {
            freshen(from, cookie);
            Some(kept)
        }
        Err(_) => fetched(from, cookie).inspect(|text| keep(from, text)),
    }
}
