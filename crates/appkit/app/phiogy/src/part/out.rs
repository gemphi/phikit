//! What is shared out of Phiogy: the address anyone opens it at, handed
//! to the system (`PDeed::Share`: copied, and on a phone the system's
//! own sheet of apps). A room's is the web Phiogy's page for it; a
//! picture's is where the app's server serves it, a file shared in a
//! room by the key Phiora keeps it under, a picture of Phiegg's by its
//! key on the CDN. Every address is `data/app.tsv` (`share.room`,
//! `share.file`), on the app's server; a picture that is only on this
//! disk has none.

use appkit::service::{PRoom, PTable};

use crate::Phiogy;
use crate::data;
use crate::hosted::Hosted;
use crate::site::Message;

/// The rows of `data/app.tsv`, and the names in them: the web Phiogy
/// (`server.web`), Phiora (`server.phiora`), where Phiora serves a
/// file (`PRoom::file`), and the room.
const ROOM: &str = "share.room";
const FILE: &str = "share.file";
const WEB: &str = "{web}";
const PHIORA: &str = "{phiora}";
const SERVED: &str = "{file}";
const WHICH: &str = "{room}";

/// An address of the app's server from a row of `data/app.tsv`: for a
/// room by its name, or a file by the room's name on the line and its
/// id there.
fn address(row: &str, room: &str, id: &str) -> String {
    let app = PTable::read(data::APP);
    app.get(row).replace(WEB, &Phiogy::server("server.web")).replace(PHIORA, &Phiogy::server("server.phiora")).replace(SERVED, &PRoom::default().file(room, id, false)).replace(WHICH, room)
}

/// Where anyone opens a room, by its name: the web Phiogy's page for it.
pub fn room(room: &str) -> String {
    address(ROOM, room, "")
}

/// Where anyone opens a picture by its key: one of Phiegg's, on the
/// server; nothing for one that is only on this disk.
pub fn picture(key: &str) -> String {
    Hosted::own().address(key).unwrap_or_default()
}

/// Where anyone opens a picture posted with a message: one the message
/// carries, where Phiora serves it (`line` is the room's name on the
/// line); else by its key, as `picture` says.
pub fn link(one: &Message, key: &str, line: &str) -> String {
    let carried = one.media.iter().find(|file| file.shown == key).map(|file| address(FILE, line, &file.id));
    carried.unwrap_or_else(|| picture(key))
}
