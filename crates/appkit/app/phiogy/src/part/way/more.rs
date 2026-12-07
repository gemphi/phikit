//! A friend's more menu: the screen `more` of `data/screen.tsv`, come
//! to from More on their profile (`part/person.rs`), after Snapchat's
//! profile menu. Who they are at its head, then what can be done with
//! them, each a line: share their profile (their web address, sent as
//! words into the room of whoever is picked with the picker,
//! `pick.rs`), send their profile to a room (their name, their handle
//! and the address), a new group that begins with them, and the one
//! step the person's standing with them allows (remove them, where
//! they are friends; ask, take back or accept otherwise), which is done
//! here and goes back. Whom it is about the profile says in the
//! window's memory (`WHO`), since the path is drawn apart from it.

use appkit::pui::path::PRecord;
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

use super::Way;
use super::pick::{NEWCHAT, SEND};
use super::record::{INITIAL, PERSON, initial};
use crate::part::bond;
use crate::site::Member;

/// The screen, and the path of the window's memory where the profile
/// says whom its more menu is about (their id).
pub const MORE: &str = "more";
pub const WHO: &str = "way/who";
/// The kind the menu's lines are.
pub(super) const DEED: &str = "deed";
/// The rows of `data/text.tsv` the deeds that go somewhere are named by.
const SHARE: &str = "way.deed.share";
const PROFILE: &str = "way.deed.send";
const GROUP: &str = "way.deed.group";

impl Way {
    /// The person the menu is about; nobody where the profile named
    /// nobody the site knows.
    fn who(&self) -> Option<Member> {
        self.desk.person(&self.desk.shelf.get(WHO))
    }

    /// The person the menu is about, as the screen is about them: their
    /// name, their handle after an `@`, their letter.
    pub(super) fn about_person(&self) -> Option<PRecord> {
        self.who().map(|one| PRecord::new(PERSON, &one.name, &format!("@{}", one.handle), &one.id).with(INITIAL, &initial(&one.name)))
    }

    /// The web address of somebody's profile, on the app's server.
    fn link(one: &Member) -> String {
        crate::Phiogy::server("server.profile").replace("{id}", &one.id)
    }

    /// The menu's lines: each what it does and where it goes, the last
    /// the one step with them their standing allows, which goes to the
    /// menu itself: the path asks to leave, the step is done, and the
    /// way back is taken (`did`).
    pub(super) fn deed(&self) -> Vec<PRecord> {
        let text = &self.desk.text;
        let Some(one) = self.who() else { return Vec::new() };
        let (_, word) = bond::next(&self.desk.bond(&one.id));
        let line = |name: &str, go: &str| PRecord::new(DEED, text.get(name), text.get(&format!("{name}.note")), go);
        vec![line(SHARE, SEND), line(PROFILE, SEND), line(GROUP, NEWCHAT), PRecord::new(DEED, text.get(word), text.get("way.deed.bond.note"), MORE)]
    }

    /// What a deed that leaves the menu for the picker has it send: the
    /// address alone for sharing, the profile for sending it; nothing
    /// from anywhere else.
    pub(super) fn carried(&self, from: &str, what: &str) -> String {
        let text = &self.desk.text;
        let Some(one) = Some(from).filter(|from| *from == MORE).and_then(|_| self.who()) else { return String::new() };
        match what {
            share if share == text.get(SHARE) => text.fill("way.sent.link", "link", &Way::link(&one)),
            profile if profile == text.get(PROFILE) => text.fill("way.sent.profile", "name", &one.name).replace("{handle}", &one.handle).replace("{link}", &Way::link(&one)),
            _ => String::new(),
        }
    }

    /// Whom a picker begins with: the person the menu is about, where a
    /// group with them was asked for.
    pub(super) fn begun_with(&self, from: &str, what: &str) -> Option<String> {
        Some(from).filter(|from| *from == MORE && what == self.desk.text.get(GROUP)).and_then(|_| self.who()).map(|one| one.id)
    }

    /// The line of the menu that goes to the menu itself was pressed:
    /// the one step with them their standing allows (ask, take back,
    /// accept, part), and the way back. `false` for any other words.
    pub(super) fn did(&self, name: &str) -> bool {
        let Some(one) = self.who() else { return false };
        let (_, word) = bond::next(&self.desk.bond(&one.id));
        let step = name == self.desk.text.get(word);
        if step {
            self.desk.befriend(&one.id);
            self.desk.wish.borrow_mut().push(PDeed::Back);
        }
        step
    }
}
