//! What is new, as the path's notifications screen lists it (the user, 7
//! December 2026, against Snapchat's: a list, "You're all caught up" when
//! it is empty): each notice of `part/notice.rs` is a record, a press
//! away from the person or the room it is about. The record the screen
//! is about carries how many are new since the person looked, which the
//! foot's You and the profile's Notifications row wear as a tag
//! (`count={notice.count}` in `data/screen-record.tsv`), and the words
//! for nothing new, which the screen's own row shows only then.

use appkit::pui::path::PRecord;

use super::record::{INITIAL, initial};
use super::{PEOPLE, ROOM, Way};

/// The kind a notice is, as `data/screen.tsv` names it, and the screen
/// that lists them.
pub(super) const NOTICE: &str = "notice";
pub(super) const NOTICES: &str = "notices";
/// The about record's field for how many are new, and a notice's for
/// the room it is about.
const COUNT: &str = "count";
const ROOM_OF: &str = "room";

impl Way {
    /// Every notice, the newest first: one about a person goes to the
    /// people, one about a room to the room itself.
    pub(super) fn notice(&self) -> Vec<PRecord> {
        let go = |room: &str| match room.is_empty() {
            true => PEOPLE,
            false => ROOM,
        };
        self.desk.notice().into_iter().map(|one| PRecord::new(NOTICE, &one.name, &one.note, go(&one.room)).with(INITIAL, &initial(&one.name)).with(ROOM_OF, &one.room)).collect()
    }

    /// What the notices screen is about: how many are new since the
    /// person looked (nothing where none is), and the words for nothing
    /// new at all, which say nothing while something is.
    pub(super) fn caught(&self) -> PRecord {
        let count = Some(self.desk.unseen()).filter(|new| *new > 0).map(|new| new.to_string()).unwrap_or_default();
        let (name, note) = match self.desk.notice().is_empty() {
            true => (self.desk.text.get("notice.caught").to_string(), self.desk.text.get("notice.coming").to_string()),
            false => (String::new(), String::new()),
        };
        PRecord::new(NOTICE, &name, &note, "").with(COUNT, &count)
    }

    /// Open the room a notice is about, itself. `false` for a name no
    /// notice about a room has.
    pub(super) fn open_notice(&self, name: &str) -> bool {
        let room = self.desk.notice().into_iter().find(|one| one.name == name).map(|one| one.room).filter(|room| !room.is_empty());
        room.is_some_and(|room| self.desk.show(&room))
    }
}
