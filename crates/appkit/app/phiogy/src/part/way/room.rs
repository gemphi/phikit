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
/// The kind a file picked for the room is while it waits to be sent.
pub(super) const PICK: &str = "pick";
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
        // The person's own, by the site's name for them or by Phiora's:
        // what came back from Phiora is theirs as much as what this
        // window wrote.
        let me = desk.kept.me();
        let own = me[desk.kept.word("me.id")].as_str().unwrap_or_default().to_string();
        let by = match one.who == desk.site.me || (!own.is_empty() && one.who == own) {
            true => desk.text.get("way.you").to_string(),
            false => one.by.clone(),
        };
        // The letter of the name that is shown, so a person's own mark is one mark down the room.
        let letter: String = by.chars().next().map(|first| first.to_uppercase().collect()).unwrap_or_default();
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
    /// many of its pictures were read (a picture somebody shared is drawn
    /// once it is), how many files are on their way and how many were
    /// not sent. Another number once any of that changed, so the room is
    /// drawn again though nobody touched it. Nothing for any other screen.
    pub(super) fn heard(&self, screen: &str) -> Option<u64> {
        let kept = &self.desk.kept;
        Some(()).filter(|_| Way::talks(screen)).map(|_| {
            let said = self.desk.said();
            let read: usize = said.iter().map(|one| one.image.len()).sum();
            (said.len() + read * 1_000 + kept.going().len() * 1_000_000 + kept.refused().len() * 1_000_000_000) as u64
        })
    }

    /// The files picked for the open room and not sent yet, each a
    /// record: its name, how large it is, and itself where it is a
    /// picture (the user, 7 December 2026: a picked picture must be seen
    /// before it goes).
    pub(super) fn picked(&self) -> Vec<PRecord> {
        let (word, site) = (PTable::read(data::SHARE), PTable::read(data::SITE));
        self.chosen.borrow().iter().map(|path| {
            let file = std::path::Path::new(path);
            let name = file.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default();
            let ending = file.extension().map(|ending| ending.to_string_lossy().to_lowercase()).unwrap_or_default();
            let shown = match site.get("posted.kind").split(' ').any(|kind| kind == ending) {
                true => format!("{}{}", site.get("posted"), path.replace('\\', "/").trim_start_matches('/')),
                false => String::new(),
            };
            let size = std::fs::metadata(file).map(|file| file.len()).unwrap_or_default();
            PRecord::new(PICK, &name, &large(size, word.get("size.unit")), "").with(PICTURE, &shown)
        }).collect()
    }

    /// Drop the picked file of that name. `false` when none has it.
    pub(super) fn drop_chosen(&self, name: &str) -> bool {
        let mut chosen = self.chosen.borrow_mut();
        let at = chosen.iter().position(|path| std::path::Path::new(path).file_name().is_some_and(|file| file.to_string_lossy() == name));
        at.map(|at| chosen.remove(at)).is_some()
    }

    /// Send what was picked for the open room, each file in a message of
    /// its own, then say what was typed in it. `false` where there was
    /// nothing picked and nothing but spaces typed.
    pub(super) fn send(&self, text: &str) -> bool {
        let chosen: Vec<String> = std::mem::take(&mut *self.chosen.borrow_mut());
        let sent = chosen.iter().filter(|path| self.desk.post(path)).count() > 0;
        self.desk.write(text) || sent
    }

    /// Ask the system for files of this disk to share in the open room.
    pub(super) fn share(&self) -> bool {
        self.desk.wish.borrow_mut().push(PDeed::Choose(SHARE.to_string()));
        true
    }

    /// A file the system brought back (`share <path>`) is picked for the
    /// open room: it stands over the room's line until Send sends it, on
    /// a phone as at a desk. `false` for any other word.
    pub(super) fn shared(&self, word: &str) -> bool {
        let path = word.strip_prefix(SHARE).and_then(|rest| rest.strip_prefix(' ')).map(str::trim).filter(|path| !path.is_empty());
        path.map(|path| self.chosen.borrow_mut().push(path.to_string())).is_some()
    }
}
