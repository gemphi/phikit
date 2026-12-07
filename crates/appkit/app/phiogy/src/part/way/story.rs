//! Stories on the path: the viewer that steps through a friend's shots,
//! and posting the person's own. The rings row and the shots are the
//! table's records (`data/screen-record.tsv`), drawn by appkit's one
//! renderer; here is which story the viewer has open, which shot of it
//! is shown, and the shots the person posted this session.
//!
//! A ring on `home` opens the viewer at a friend's first shot; Next and
//! Previous step through them, and Next past the last closes it. The
//! "Your story" ring opens the posting screen, whose photo is asked of
//! the system as a room's picture is (`part/stream.rs`): it comes back
//! as `story <path>`, becomes a shot of the person's own story, and the
//! viewer opens on it.

use appkit::pui::path::PRecord;
use appkit::pui::window::PDeed;

use super::Way;

/// The screens stories use, as `data/screen.tsv` names them: the viewer
/// and the posting screen.
pub(super) const STORY: &str = "story";
pub(super) const NEWSTORY: &str = "newstory";
/// The kind of a post in a story, as `data/screen-record.tsv` names it.
const SHOT: &str = "shot";
/// The viewer's rows a press steps with, and the posting screen's row
/// that asks for a photo.
pub(super) const NEXT: &str = "next";
pub(super) const PREV: &str = "prev";
pub(super) const PHOTO: &str = "pic";
/// A shot's field for the story it belongs to, and for its picture.
const OF: &str = "story";
const PICTURE: &str = "picture";
/// The word the picker answers a story's photo with, and the errand that
/// asks for it: the same share path a room's picture takes.
pub(super) const CHOOSE: &str = "story";

impl Way {
    /// The person's own story, as the rings name it: the one story whose
    /// way on is the posting screen.
    fn mine(&self) -> Option<PRecord> {
        self.table.of(STORY).find(|one| one.go == NEWSTORY).cloned()
    }

    /// Whether the open story is the person's own.
    fn is_mine(&self) -> bool {
        self.mine().is_some_and(|mine| mine.name == *self.open.borrow())
    }

    /// The shots of the open story, in order: the person's own posted
    /// this session for their own story, the table's for a friend's.
    fn shots(&self) -> Vec<PRecord> {
        if self.is_mine() {
            return self.posted.borrow().clone();
        }
        let open = self.open.borrow();
        self.table.of(SHOT).filter(|one| one.field(OF) == Some(open.as_str())).cloned().collect()
    }

    /// Open a story in the viewer, from its first shot.
    pub(super) fn open_story(&self, name: &str) {
        *self.open.borrow_mut() = name.to_string();
        self.at.set(0);
    }

    /// Step a shot on, or back; Next past the last shot closes the viewer.
    pub(super) fn step_shot(&self, on: bool) {
        let at = self.at.get();
        match (on, at + 1 < self.shots().len()) {
            (true, true) => self.at.set(at + 1),
            (true, false) => self.desk.wish.borrow_mut().push(PDeed::Back),
            (false, _) => self.at.set(at.saturating_sub(1)),
        }
    }

    /// The record a story screen is about: the open story, or the shot
    /// shown of it. Nothing for any other kind, which keeps the rest.
    pub(super) fn story_about(&self, kind: &str) -> Option<PRecord> {
        match kind {
            STORY => self.table.of(STORY).find(|one| one.name == *self.open.borrow()).cloned().or_else(|| self.mine()),
            SHOT => self.shots().into_iter().nth(self.at.get()),
            _ => None,
        }
    }

    /// Which shot of how many the viewer shows, for its progress bar.
    pub(super) fn shot_span(&self, kind: &str) -> Option<(usize, usize)> {
        (kind == SHOT).then(|| (self.at.get(), self.shots().len()))
    }

    /// Ask the system for a photo for the person's story, the way a room
    /// asks for a picture to send.
    pub(super) fn ask_photo(&self) {
        self.desk.wish.borrow_mut().push(PDeed::Choose(CHOOSE.to_string()));
    }

    /// A photo the picker answered with (`story <path>`): it becomes the
    /// newest shot of the person's own story, and the viewer opens on it.
    /// `true` when it was one of ours.
    pub(super) fn chose_photo(&self, word: &str) -> bool {
        let Some(path) = word.strip_prefix(CHOOSE).and_then(|rest| rest.strip_prefix(' ')) else { return false };
        let Some(mine) = self.mine() else { return false };
        let shot = PRecord::new(SHOT, &mine.name, self.desk.text.get("story.now"), "").with(OF, &mine.name).with(PICTURE, path);
        self.posted.borrow_mut().insert(0, shot);
        self.open_story(&mine.name);
        self.desk.wish.borrow_mut().extend([PDeed::Jump(0), Way::step(STORY)]);
        true
    }
}
