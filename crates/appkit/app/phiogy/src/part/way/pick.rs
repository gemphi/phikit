//! The new-chat picker: the screens `newchat`, `newcall` and `send` of
//! `data/screen.tsv`, after Snapchat's New Chat and New Call sheets. A
//! To: field sifts everyone the person talks to, each line ends in a
//! check, a name for the group appears once two are checked, and one
//! button does it: Chat opens the room with the one person checked, or
//! a group of its own with several (`part/group.rs`); Call does the
//! same and begins the call there; Send says what the more menu gave
//! it (`more.rs`) in the room of each person checked. The checks are
//! the path's own: cleared as a picker is come to, kept between the
//! chat and the call pickers, which are one pick.
//!
//! Nothing of this is drawn here: the table's rows are the screens, and
//! the renderer knows no check. A line's check is a small icon the
//! record carries (`check`), going nowhere, so a press on it is the
//! app's (`act`); the group's name is a field of a list with one
//! record once two are checked and none before, so it appears by data.

use appkit::pui::path::PRecord;
use appkit::pui::window::PDeed;

use super::Way;
use super::record::{INITIAL, initial};
use crate::site::Member;

/// The three pickers, by their screens.
pub(super) const NEWCHAT: &str = "newchat";
pub(super) const NEWCALL: &str = "newcall";
pub(super) const SEND: &str = "send";
/// The kinds a picker lists: everyone to pick, and the group's name
/// once there are two to name.
pub(super) const RECENT: &str = "recent";
pub(super) const GROUPNAME: &str = "groupname";
/// The record's field its check is, with the icon of a line not checked
/// and of one checked; and the name of the record whose field the
/// group's name is typed in, which is the row it is typed under.
const CHECK: &str = "check";
const OFF: &str = "icon:circle";
const ON: &str = "icon:check-circle";
const NAME: &str = "group";
/// What was typed into To:, as the renderer hands it over (the row
/// `find` of any screen).
const FOUND: &str = "found";

impl Way {
    /// Whether a screen is one of the pickers.
    pub(super) fn picker(screen: &str) -> bool {
        matches!(screen, NEWCHAT | NEWCALL | SEND)
    }

    /// Everyone the person talks to, those they have a conversation with
    /// first and everyone else after, each with how they are and whether
    /// they are checked; only those whose name or handle holds what was
    /// typed into To:, where something was.
    pub(super) fn recent(&self) -> Vec<PRecord> {
        let site = &self.desk.site;
        let found = self.pick.picked(FOUND).unwrap_or_default().trim().to_lowercase();
        let mut with = self.talked();
        for member in site.member.iter().filter(|member| member.id != site.me) {
            if !with.contains(&member.id) {
                with.push(member.id.clone());
            }
        }
        let fits = |member: &Member| found.is_empty() || member.name.to_lowercase().contains(&found) || member.handle.to_lowercase().contains(&found);
        let check = self.check.borrow();
        let mark = |member: &Member| match check.contains(&member.id) {
            true => ON,
            false => OFF,
        };
        with.iter().filter_map(|id| site.member(id)).filter(|member| fits(member)).map(|member| PRecord::new(RECENT, &member.name, &member.state, &member.id).with(INITIAL, &initial(&member.name)).with(CHECK, mark(member))).collect()
    }

    /// The group's name, to be typed: one record once two people are
    /// checked, none before.
    pub(super) fn groupname(&self) -> Vec<PRecord> {
        Some(vec![PRecord::new(GROUPNAME, NAME, "", "")]).filter(|_| self.check.borrow().len() >= 2).unwrap_or_default()
    }

    /// A press on the check of the person of that name: checked, or not
    /// any more. `false` for a name nobody listed has.
    pub(super) fn check(&self, name: &str) -> bool {
        let id = self.recent().into_iter().find(|record| record.name == name).map(|record| record.go);
        id.is_some_and(|id| {
            let mut check = self.check.borrow_mut();
            match check.iter().position(|known| *known == id) {
                Some(at) => _ = check.remove(at),
                None => check.push(id),
            }
            self.fault.borrow_mut().clear();
            true
        })
    }

    /// Come to a picker from a screen: from the other picker the checks
    /// stay, since chat and call are one pick; from the more menu the
    /// person it is about is checked where a group with them was asked
    /// for, and what the deed sends is kept; from anywhere else nothing
    /// is checked yet.
    pub(super) fn arrive(&self, from: &str, what: &str) {
        if Way::picker(from) {
            return;
        }
        self.fault.borrow_mut().clear();
        *self.carry.borrow_mut() = self.carried(from, what);
        *self.check.borrow_mut() = self.begun_with(from, what).into_iter().collect();
    }

    /// The room the checks name: the one person's, or a group named as
    /// was typed and made with several. Why not, where there is none.
    fn room_checked(&self, typed: &dyn Fn(&str) -> String) -> Result<String, String> {
        let check = self.check.borrow().clone();
        let text = &self.desk.text;
        match check.as_slice() {
            [] => Err(text.get("way.nobody").to_string()),
            [one] => Ok(self.desk.direct_room(one)),
            many => self.desk.make_group(&typed(NAME), many).ok_or_else(|| text.get("way.unnamed").to_string()),
        }
    }

    /// Chat, or Call: open the room the checks name, under the path,
    /// and begin the call there where it is Call. Nothing opens for no
    /// room, and the screen says why.
    pub(super) fn open_checked(&self, typed: &dyn Fn(&str) -> String, call: bool) {
        match self.room_checked(typed) {
            Ok(room) => {
                self.check.borrow_mut().clear();
                self.desk.show(&room);
                self.desk.wish.borrow_mut().push(PDeed::Jump(0));
                if call {
                    self.desk.dial(false);
                }
            }
            Err(why) => self.refuse(why),
        }
    }

    /// Send: say what is carried in the room of each person checked, and
    /// stay in the last of them. Nothing is sent to nobody.
    pub(super) fn send_checked(&self) {
        let (check, carry) = (self.check.borrow().clone(), self.carry.borrow().clone());
        if check.is_empty() {
            return self.refuse(self.desk.text.get("way.nobody").to_string());
        }
        for id in &check {
            if self.desk.show(&self.desk.direct_room(id)) {
                self.desk.write(&carry);
            }
        }
        self.check.borrow_mut().clear();
        self.desk.wish.borrow_mut().push(PDeed::Jump(0));
    }
}
