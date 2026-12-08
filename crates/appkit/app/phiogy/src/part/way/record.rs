//! What the path's lists hold that is Phiogy's own, in place of the
//! table's stand-in records: the site's rooms, its hosts, its people and
//! the conversations the person has. A list of a kind none of these is
//! keeps the table's own records. And what a press on one of them opens:
//! the host itself, the conversation itself.

use appkit::pui::path::{LINK, PRecord};
use appkit::pui::window::PDeed;
use appkit::service::PTable;

use super::{ROOM, Way};
use crate::data;
use crate::kept::media::Then;
use crate::kept::mine::large;
use crate::part::bond::{ASKED, SENT, WITH};
use crate::site::Member;

/// The kinds of record Phiogy has itself, as `data/screen.tsv` names
/// them, and the screen a conversation is.
pub(super) const HOST: &str = "host";
pub(super) const PERSON: &str = "person";
pub(super) const CHAT: &str = "chat";
pub(super) const DIRECT: &str = "direct";
/// The person's own files, and the screen that lists them.
const FILE: &str = "file";
pub(super) const FILES: &str = "files";
/// A file's field for what a press on Open opens.
const OPEN: &str = "open";
/// A record's field for the letter its mark shows.
const INITIAL: &str = "initial";
/// The kind the person who is signed in is, where a screen is about them.
const ME: &str = "me";

/// The letter a name's mark shows: its first, large.
fn initial(name: &str) -> String {
    name.chars().next().map(|first| first.to_uppercase().collect()).unwrap_or_default()
}

impl Way {
    /// The site's own rooms, each under its host's name; none of the
    /// rooms that are a conversation with one person.
    pub(super) fn room(&self) -> Vec<PRecord> {
        let venue = self.desk.site.venue.iter();
        venue.flat_map(|venue| venue.plate.iter().filter(|plate| plate.with.is_empty()).map(move |plate| PRecord::new(ROOM, &plate.label, &venue.label, &plate.id))).collect()
    }

    /// The site's hosts, each with how many members it has; never the
    /// place that only holds the person's conversations.
    fn host(&self) -> Vec<PRecord> {
        let hosts = self.desk.site.venue.iter().filter(|venue| venue.plate.iter().any(|plate| plate.with.is_empty()));
        hosts.map(|venue| PRecord::new(HOST, &venue.label, &self.desk.text.fill("way.members", "n", &venue.count.to_string()), &venue.id).with(INITIAL, &initial(&venue.label))).collect()
    }

    /// Everyone but the person, each with how they stand with the person
    /// where they do, else what they are there.
    fn person(&self) -> Vec<PRecord> {
        let site = &self.desk.site;
        let note = |member: &Member| match self.desk.bond(&member.id).as_str() {
            WITH => self.desk.text.get("friend.with").to_string(),
            SENT => self.desk.text.get("friend.sent").to_string(),
            ASKED => self.desk.text.get("friend.asked").to_string(),
            _ => Some(member.role.clone()).filter(|role| !role.is_empty()).unwrap_or_else(|| format!("@{}", member.handle)),
        };
        site.member.iter().filter(|member| member.id != site.me).map(|member| PRecord::new(PERSON, &member.name, &note(member), &member.id).with(INITIAL, &initial(&member.name))).collect()
    }

    /// The people the person has a conversation with: the AI assistant
    /// pinned first (`part/ai.rs`), then those they began one with, newest
    /// first, then those the site has a room with.
    fn chat(&self) -> Vec<PRecord> {
        let site = &self.desk.site;
        let written = site.venue.iter().flat_map(|venue| &venue.plate).map(|plate| plate.with.clone()).filter(|with| !with.is_empty());
        let mut with: Vec<String> = Vec::new();
        self.desk.begun().into_iter().chain(written).for_each(|id| {
            if !with.contains(&id) {
                with.push(id);
            }
        });
        let people = with.iter().filter_map(|id| site.member(id)).map(|member| PRecord::new(CHAT, &member.name, &member.state, &member.id).with(INITIAL, &initial(&member.name)));
        std::iter::once(self.assistant()).chain(people).collect()
    }

    /// The pinned AI assistant row: its name, the line under it, its id
    /// (which names its room, `Desk::ai_room`), and its own mark in place
    /// of a letter (`icon:<name>`, drawn by the picture, `pui/path`).
    fn assistant(&self) -> PRecord {
        let icon = format!("{}{}", appkit::pui::path::ICON, self.desk.ai_icon());
        PRecord::new(CHAT, &self.desk.ai_name(), &self.desk.ai_note(), &self.desk.ai_id()).with(INITIAL, &icon)
    }

    /// The person's own files, newest first: each with how large it is
    /// and where it was shared, its kind's letter, and a link that opens
    /// it (`kept/mine.rs`).
    fn file(&self) -> Vec<PRecord> {
        let word = PTable::read(data::SHARE);
        let note = |size: u64, place: &str| format!("{} - {place}", large(size, word.get("size.unit")));
        self.desk.kept.mine().iter().map(|one| PRecord::new(FILE, &one.name, &note(one.size, &one.place), FILES).with(INITIAL, &initial(&one.kind)).with(OPEN, &format!("{LINK}{}", one.open))).collect()
    }

    /// Hand every file the person asked to open that was read to the
    /// system, as the room's own view hands one (`stream.rs`). `true`
    /// when there was one.
    pub(super) fn hand(&self) -> bool {
        let read = self.desk.kept.ready();
        let handed = !read.is_empty();
        self.desk.wish.borrow_mut().extend(read.into_iter().map(|(at, then)| match then {
            Then::Open => PDeed::Launch(at.to_string_lossy().to_string()),
            Then::Keep | Then::Show => PDeed::Save(at.to_string_lossy().to_string()),
        }));
        handed
    }

    /// The records Phiogy has of a kind; nothing for a kind it has none
    /// of, which keeps the table's own. One who is signed in has their
    /// own files and no others, though they have none yet.
    pub(super) fn own(&self, kind: &str) -> Option<Vec<PRecord>> {
        if kind == FILE && !self.desk.kept.guest() {
            return Some(self.file());
        }
        let list = match kind {
            ROOM => self.room(),
            HOST => self.host(),
            PERSON => self.person(),
            CHAT => self.chat(),
            _ => Vec::new(),
        };
        Some(list).filter(|list| !list.is_empty())
    }

    /// The record a screen is about. For a conversation (`chat`) it is
    /// the one the open room is with - the assistant, or the person of a
    /// direct room - so the room's title and composer name it, not the
    /// chat list's first row. For `me` it is the person who is signed in,
    /// as Phiora says who they are, their handle after an `@`. Nothing for
    /// a guest and for any other kind, which keep the table's first.
    pub(super) fn one(&self, kind: &str) -> Option<PRecord> {
        if kind == CHAT {
            return self.open_chat();
        }
        let kept = &self.desk.kept;
        let me = kept.me();
        let said = |name: &str| me[kept.word(name)].as_str().unwrap_or_default().to_string();
        let name = Some(said("me.name")).filter(|name| kind == ME && !kept.guest() && !name.is_empty())?;
        Some(PRecord::new(ME, &name, &format!("@{}", said("me.handle")), "").with(INITIAL, &initial(&name)))
    }

    /// The conversation the open room is: the assistant (its own mark), or
    /// the person a direct room is with (their letter). Nothing for any
    /// other room, which keeps the chat list's first.
    fn open_chat(&self) -> Option<PRecord> {
        let open = self.desk.open.borrow().clone();
        if self.desk.is_ai(&open) {
            return Some(self.assistant());
        }
        let person = self.desk.direct_with(&open)?;
        let member = self.desk.site.member(&person)?;
        Some(PRecord::new(CHAT, &member.name, &member.state, &member.id).with(INITIAL, &initial(&member.name)))
    }

    /// Open what a record of Phiogy's own is, itself: a host at its first
    /// room, a conversation with a person. `false` for a name none of
    /// that kind's records has (a stand-in of the table's).
    pub(super) fn open(&self, kind: &str, name: &str) -> bool {
        let id = self.own(kind).into_iter().flatten().find(|record| record.name == name).map(|record| record.go);
        id.is_some_and(|id| match kind {
            HOST => self.desk.visit(&id),
            CHAT => self.desk.show(&self.desk.direct_room(&id)),
            _ => self.desk.show(&id),
        })
    }

    /// Take the one step the person's standing with somebody allows
    /// (ask, take back, accept, part). `false` for a name nobody has.
    pub(super) fn befriend(&self, name: &str) -> bool {
        let id = self.person().into_iter().find(|record| record.name == name).map(|record| record.go);
        id.is_some_and(|id| {
            self.desk.befriend(&id);
            true
        })
    }
}
