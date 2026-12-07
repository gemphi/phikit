//! A call recorded, from the desk's side: where a recording goes, and
//! recording begun or stopped on the call this window is in. The
//! engine does the recording (`peer/rtc/tape.rs`): the sound said and
//! heard, and a picture of every tile every so often.

use std::path::PathBuf;

use appkit::service::PTable;

use super::Desk;
use crate::data;

/// Where a recording of that room's call goes: the person's videos
/// folder, else their documents, else the app's own; in it the app's
/// folder (`data/app.tsv`, `folder`), the recordings' (`data/peer.tsv`,
/// `tape`), and one for this call, named by the room and the moment
/// (`tape.stamp`). None in a browser, which has no folders.
pub fn folder(table: &PTable, own: &PTable, room: &str) -> Option<PathBuf> {
    #[cfg(target_family = "wasm")]
    let base: Option<PathBuf> = None;
    #[cfg(not(target_family = "wasm"))]
    let base = dirs::video_dir().or_else(dirs::document_dir).or_else(dirs::data_dir);
    let stamp = crate::hour::now(table.get("tape.stamp"));
    let name = format!("{}-{stamp}", room.replace(['/', '\\', ':'], "-"));
    Some(base?.join(own.get("folder")).join(table.get("tape")).join(name))
}

impl Desk {
    /// Record the call this window is in, or stop.
    pub fn record(&self, on: bool) {
        let room = self.plate(&self.room()).map(|plate| plate.label).unwrap_or_else(|| self.room());
        let into = on.then(|| folder(&PTable::read(data::PEER), &PTable::read(data::APP), &room)).flatten();
        self.call.borrow().iter().for_each(|call| call.record(into.clone()));
    }
}
