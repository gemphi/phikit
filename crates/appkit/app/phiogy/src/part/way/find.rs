//! Find friends, as Snapchat's is (the user, 7 December 2026): the
//! screen `friends` of `data/screen.tsv`, whose lists are Phiogy's own.
//! Under its search stand the suggestions: everyone of the site and of
//! Phiora the person is not friends with and did not hide, the friends
//! of their friends first; each a line with Add, and an x that hides
//! them (a link the row's `{hide}` names, kept in the person's own
//! document, `bond.rs`). Then one line that invites a friend: Invite
//! hands the address of `data/app.tsv` to the phone's share sheet, or
//! copies it at a desk. Then everyone the search found: the site's
//! people whose name or handle begins so, and the account of Phiora
//! whose handle it is, asked for on a thread of its own as it is typed
//! (`kept/people.rs`).

use std::cell::{Cell, RefCell};

use appkit::pui::path::{FOUND, LINK, PRecord};
use appkit::pui::window::PDeed;
use appkit::service::PTable;

use super::Way;
use super::record::{INITIAL, initial};
use crate::data;
use crate::kept::people::Someone;
use crate::part::bond::{ASKED, SENT, WITH};
use crate::part::social::MOST;
use crate::part::wait::Wait;
use crate::site::Member;

/// The screen, as `data/screen.tsv` names it, and the kinds of record
/// its lists are: the suggestions, what the search found, and the one
/// line of the invitation (its row too).
pub(super) const FRIENDS: &str = "friends";
pub(super) const SUGGEST: &str = "suggest";
pub(super) const RESULT: &str = "result";
pub(super) const INVITE: &str = "invite";
/// A suggestion's field for the link its x is, and the link's head:
/// `hide/<id>`.
const HIDDEN: &str = "hide";
pub(super) const HIDE: &str = "hide/";
/// The row of `data/app.tsv` the invitation's address is, and the words
/// it fills with: the rows of the same table, and the person's id.
const ADDRESS: &str = "invite";
const ME: &str = "{me}";

/// The search of Phiora's people, as it goes: what was last asked for,
/// what is on its way, what came and for what; whether the invitation
/// was copied; and the friends of friends.
pub(super) struct Seek {
    pattern: String,
    asked: RefCell<String>,
    asking: Wait<Vec<Someone>>,
    came: RefCell<(String, Vec<Someone>)>,
    copied: Cell<bool>,
    /// The friends of the person's friends, each with whose they are,
    /// for the friends they were read for (the file of links is large).
    near: RefCell<(Vec<String>, Vec<(String, String)>)>,
}

impl Seek {
    /// Nothing asked yet; the address as the app's table has it.
    pub(super) fn new() -> Seek {
        let own = PTable::read(data::APP);
        // Each `{row}` of the table's own is filled; `{me}` waits for who the person is.
        let named = own.get(ADDRESS).split('{').skip(1).filter_map(|rest| rest.split_once('}')).map(|(name, _)| name);
        let pattern = named.fold(own.get(ADDRESS).to_string(), |pattern, name| match own.get(name).is_empty() {
            true => pattern,
            false => pattern.replace(&format!("{{{name}}}"), own.get(name)),
        });
        Seek { pattern, asked: RefCell::default(), asking: Wait::default(), came: RefCell::default(), copied: Cell::default(), near: RefCell::default() }
    }
}

impl Way {
    /// What was typed into the search, if anything.
    fn sought(&self) -> String {
        self.pick.picked(FOUND).map(|typed| typed.trim().to_string()).unwrap_or_default()
    }

    /// Who the person is.
    fn me(&self) -> String {
        let kept = &self.desk.kept;
        Some(kept.me()[kept.word("me.id")].as_str().unwrap_or_default().to_string()).filter(|id| !id.is_empty()).unwrap_or_else(|| self.desk.site.me.clone())
    }

    /// Somebody's line: who they are and what is said of them.
    fn line(&self, kind: &str, id: &str, name: &str, note: &str) -> PRecord {
        PRecord::new(kind, name, note, id).with(INITIAL, &initial(name)).with(HIDDEN, &format!("{LINK}{HIDE}{id}"))
    }

    /// What is said of somebody the person is not friends with: that a
    /// request waits, either way; else `other`.
    fn said_of(&self, id: &str, other: &str) -> String {
        match self.desk.bond(id).as_str() {
            SENT => self.desk.text.get("friend.sent").to_string(),
            ASKED => self.desk.text.get("friend.asked").to_string(),
            _ => other.to_string(),
        }
    }

    /// What one of the site is there: their role, else their handle.
    fn role(&self, member: &Member) -> String {
        Some(member.role.clone()).filter(|role| !role.is_empty()).unwrap_or_else(|| format!("@{}", member.handle))
    }

    /// The friends of the person's friends, each with the name of the
    /// friend whose they are: read once for the friends there are.
    fn near(&self) -> Vec<(String, String)> {
        let friend = self.desk.bonded(WITH);
        let key: Vec<String> = friend.iter().map(|one| one.id.clone()).collect();
        let mut near = self.seek.near.borrow_mut();
        if near.0 != key {
            let list = friend.iter().flat_map(|one| self.desk.site.linked(&one.id).into_iter().map(move |id| (id, one.name.clone()))).collect();
            *near = (key, list);
        }
        near.1.clone()
    }

    /// The suggestions: of the site, the friends of the person's friends
    /// first (each said to be whose), then the rest; then those of
    /// Phiora who are not of the site. Never the person, a friend, or
    /// anyone hidden.
    fn suggest(&self) -> Vec<PRecord> {
        let (desk, site) = (&self.desk, &self.desk.site);
        let near = self.near();
        let via = |id: &str| near.iter().find(|(known, _)| known == id).map(|(_, name)| name.clone());
        let open = |id: &str| id != site.me && desk.bond(id) != WITH && !desk.hidden(id);
        let other: Vec<&Member> = site.member.iter().filter(|member| open(&member.id)).collect();
        let (close, rest): (Vec<&Member>, Vec<&Member>) = other.into_iter().partition(|member| via(&member.id).is_some());
        let of_site = close.iter().map(|member| (member, desk.text.fill("find.via", "name", &via(&member.id).unwrap_or_default()))).chain(rest.iter().map(|member| (member, self.role(member))));
        let mut list: Vec<PRecord> = of_site.map(|(member, note)| self.line(SUGGEST, &member.id, &member.name, &self.said_of(&member.id, &note))).collect();
        let me = self.me();
        let of_phiora = desk.kept.demo().into_iter().filter(|(id, ..)| id != &me && site.member(id).is_none() && open(id));
        list.extend(of_phiora.map(|(id, name, _)| self.line(SUGGEST, &id, &name, &self.said_of(&id, desk.text.get("find.phiora")))));
        list
    }

    /// Everyone the search found, with what was typed: the site's people
    /// whose name or handle begins so, then Phiora's account whose handle
    /// it is, once it came for what is typed now. Nobody while nothing
    /// is typed.
    fn found(&self) -> Vec<PRecord> {
        let sought = self.sought();
        if sought.is_empty() {
            return Vec::new();
        }
        let desk = &self.desk;
        let mut list: Vec<PRecord> = desk.seek(&sought, desk.size(MOST) as usize).iter().map(|member| self.line(RESULT, &member.id, &member.name, &self.said_of(&member.id, &self.role(member)))).collect();
        let came = self.seek.came.borrow();
        let me = self.me();
        let more = came.1.iter().filter(|_| came.0 == sought).filter(|(id, ..)| id != &me && !list.iter().any(|known| known.go == *id));
        let more: Vec<PRecord> = more.map(|(id, name, handle)| self.line(RESULT, id, name, &self.said_of(id, &format!("@{handle}")))).collect();
        list.extend(more);
        list
    }

    /// The address a friend is invited with.
    fn address(&self) -> String {
        self.seek.pattern.replace(ME, &self.me())
    }

    /// The one line of the invitation: what it is, and the address, or
    /// that the address was copied.
    pub(super) fn invite_record(&self) -> PRecord {
        let note = match self.seek.copied.get() {
            true => self.desk.text.get("find.copied").to_string(),
            false => self.address(),
        };
        PRecord::new(INVITE, self.desk.text.get("find.invite"), &note, "")
    }

    /// The lists of Find friends; nothing for any other kind. Each is
    /// Phiogy's own even when empty: the table's stand-ins never show.
    pub(super) fn listed(&self, kind: &str) -> Option<Vec<PRecord>> {
        match kind {
            SUGGEST => Some(self.suggest()),
            RESULT => Some(self.found()),
            _ => None,
        }
    }

    /// Invite a friend: the address goes to the phone's share sheet, or
    /// is copied where there is none.
    fn invite(&self) -> bool {
        let address = self.address();
        if !appkit::screen::phone::offer(&address) {
            self.desk.wish.borrow_mut().push(PDeed::Copy(address));
            self.seek.copied.set(true);
        }
        true
    }

    /// A press on Find friends that goes nowhere: Invite (its row), or
    /// Add on a line of its lists (the record's name), which takes the
    /// one step the person's standing with them allows. `false` for a
    /// name nobody has.
    pub(super) fn find_act(&self, name: &str) -> bool {
        if name == INVITE {
            return self.invite();
        }
        let id = self.suggest().into_iter().chain(self.found()).find(|record| record.name == name).map(|record| record.go);
        id.is_some_and(|id| {
            self.desk.befriend(&id);
            true
        })
    }

    /// Hide somebody among the suggestions, from now on.
    pub(super) fn hide(&self, id: &str) -> bool {
        self.desk.hide(id);
        true
    }

    /// A frame passes: what Phiora found came, or what is typed now is
    /// asked for. `true` when something came.
    pub(super) fn seek_tick(&self) -> bool {
        let heard = self.seek.asking.heard().map(|came| {
            *self.seek.came.borrow_mut() = (self.seek.asked.borrow().clone(), came.unwrap_or_default());
        });
        let sought = self.sought();
        if !self.seek.asking.busy() && !sought.is_empty() && *self.seek.asked.borrow() != sought {
            *self.seek.asked.borrow_mut() = sought.clone();
            self.seek.asking.on(self.desk.kept.find_people(&self.desk.site.app, &sought));
        }
        heard.is_some()
    }
}
