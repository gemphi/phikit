//! The open room on the path's own screen (`room`, and `direct` for a
//! conversation with one person): what was said in it, as the room
//! itself has it (`part/talk.rs`), in place of the table's stand-in
//! messages; what is written in its line is said in it; and a file of
//! this disk is shared in it. Nothing of the screen is drawn here: the
//! table says its rows, and these are the records and the deeds.

use appkit::pui::path::PRecord;
use appkit::pui::window::PDeed;
use appkit::service::PTable;

use super::Way;
use crate::data;
use crate::kept::mine::large;
use crate::site::Message;

/// The kinds a room's and a conversation's messages are, as
/// `data/screen.tsv` names them, and the screens that list them.
pub(super) const MESSAGE: &str = "message";
pub(super) const LINE: &str = "line";
pub(super) const DIRECT: &str = "direct";
/// The row a room's line and its Send stand in.
pub(super) const FOOT: &str = "foot";
/// What a press on the room's share control asks the app for (a link
/// only the app can follow), and the word a chosen file comes back with.
pub(super) const SHARE: &str = "share";
/// A message's fields: its writer's letter, the picture it carries, and
/// the files it carries that are no picture.
const INITIAL: &str = "initial";
const PICTURE: &str = "picture";
const FILE: &str = "file";

impl Way {
    /// One message as a record of that kind: who said it (the person
    /// themself by the app's word for them), what they said, the first
    /// picture it carries, and its other files each with how large it is.
    fn spoken(&self, kind: &str, one: &Message, word: &PTable) -> PRecord {
        let desk = &self.desk;
        let by = match one.who == desk.site.me {
            true => desk.text.get("way.you").to_string(),
            false => one.by.clone(),
        };
        let letter: String = one.by.chars().next().map(|first| first.to_uppercase().collect()).unwrap_or_default();
        let picture = word.get("kind.picture");
        let file: Vec<String> = one.media.iter().filter(|carried| carried.kind != picture).map(|carried| format!("{} - {}", carried.name, large(carried.size, word.get("size.unit")))).collect();
        PRecord::new(kind, &by, &one.text, "").with(INITIAL, &letter).with(PICTURE, one.image.first().map(String::as_str).unwrap_or_default()).with(FILE, &file.join(", "))
    }

    /// Everything said in the open room, the oldest first, as records of
    /// that kind. A room nothing was said in has none, and never the
    /// table's stand-ins.
    pub(super) fn talk(&self, kind: &str) -> Vec<PRecord> {
        let word = PTable::read(data::SHARE);
        self.desk.said().iter().map(|one| self.spoken(kind, one, &word)).collect()
    }

    /// The open room as the record its screen is about: its name, and
    /// under it the host it is a room of. By the page that is open, as
    /// the home's line named it (the room that carries its talk may be
    /// another's, `Desk::room`).
    pub(super) fn open_room(&self) -> Option<PRecord> {
        let id = self.desk.open.borrow().clone();
        let plate = self.desk.plate(&id)?;
        let host = self.desk.site.venue.iter().find(|venue| venue.plate.iter().any(|plate| plate.id == id)).map(|venue| venue.label.clone()).unwrap_or_default();
        Some(PRecord::new(super::ROOM, &plate.label, &host, &id))
    }

    /// Make a record of Phiogy's own the open room, the pages a person
    /// came by left as they are: a room by its name, a conversation by
    /// whom it is with. `false` for a name none of that kind's records
    /// has (a stand-in of the table's).
    pub(super) fn inside(&self, kind: &str, name: &str) -> bool {
        let id = self.own(kind).into_iter().flatten().find(|record| record.name == name).map(|record| record.go);
        let room = id.map(|id| match kind {
            super::record::CHAT => self.desk.direct_room(&id),
            _ => id,
        });
        room.is_some_and(|room| self.desk.open_here(&room).is_some())
    }

    /// Whether a screen is a room's or a conversation's own.
    fn talks(screen: &str) -> bool {
        [super::ROOM, DIRECT].contains(&screen)
    }

    /// Under the room's line: why the file chosen last was not sent
    /// (`kept/media.rs`), in the app's own words. Nothing on any other
    /// screen, and nothing while every file went.
    pub(super) fn unsent(&self, screen: &str) -> Option<String> {
        Some(self.desk.kept.refused()).filter(|_| Way::talks(screen)).and_then(|mut why| why.pop())
    }

    /// What is watched for a room's screen: how much was said in it, how
    /// many files are on their way and how many were not sent. Another
    /// number once any of that changed, so the room is drawn again when
    /// somebody else wrote in it. Nothing for any other screen.
    pub(super) fn heard(&self, screen: &str) -> Option<u64> {
        let kept = &self.desk.kept;
        Some(()).filter(|_| Way::talks(screen)).map(|_| (self.desk.said().len() + kept.going().len() * 1_000 + kept.refused().len() * 1_000_000) as u64)
    }

    /// Say what was typed in the open room. `false` for nothing but spaces.
    pub(super) fn send(&self, text: &str) -> bool {
        self.desk.write(text)
    }

    /// Ask the system for files of this disk to share in the open room.
    pub(super) fn share(&self) -> bool {
        self.desk.wish.borrow_mut().push(PDeed::Choose(SHARE.to_string()));
        true
    }

    /// A file the system brought back (`share <path>`) is shared in the
    /// open room. `false` for any other word.
    pub(super) fn shared(&self, word: &str) -> bool {
        let path = word.strip_prefix(SHARE).and_then(|rest| rest.strip_prefix(' '));
        path.is_some_and(|path| self.desk.post(path))
    }
}
