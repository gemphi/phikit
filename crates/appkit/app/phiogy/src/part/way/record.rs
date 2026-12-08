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
/// The person's saved snaps and files as a grid, and the screen that
/// shows that grid (Snapchat's Memories).
const MEMORY: &str = "memory";
pub(super) const MEMORIES: &str = "memories";
/// A file's field for what a press on Open opens.
const OPEN: &str = "open";
/// A memory's fields: the picture its tile shows, and the short label in
/// its corner.
const PICTURE: &str = "picture";
const TAG: &str = "tag";
/// A conversation's field for the word that rings the other: none where
/// nobody can be rung.
const CALL: &str = "call";
/// A record's field for the letter its mark shows.
const INITIAL: &str = "initial";
/// The kind the person who is signed in is, where a screen is about them.
const ME: &str = "me";

/// The letter a name's mark shows: its first, large.
fn initial(name: &str) -> String {
    name.chars().next().map(|first| first.to_uppercase().collect()).unwrap_or_default()
}

/// The short label a memory's corner shows: its ending in capitals (PNG,
/// MP4), else the kind it is where it has none.
fn tag_of(name: &str, kind: &str) -> String {
    let ending = name.rsplit_once('.').map(|(_, end)| end).filter(|end| !end.is_empty() && end.len() <= 4);
    ending.map(str::to_uppercase).unwrap_or_else(|| kind.to_string())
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

    /// The person's saved snaps and files as a grid, newest first (the
    /// same list as their files, `mine.rs`): each a cell that opens
    /// full-screen, with a picture where it is one (read through the
    /// share path, as a room's own picture is), the kind's label in its
    /// corner, and the link that opens it.
    fn memory(&self) -> Vec<PRecord> {
        let word = PTable::read(data::SHARE);
        let site = PTable::read(data::SITE);
        let (posted, picture) = (site.get("posted"), word.get("kind.picture").to_string());
        let note = |size: u64, place: &str| format!("{} - {place}", large(size, word.get("size.unit")));
        self.desk.kept.mine().iter().map(|one| {
            let shown = Some(&one.kind).filter(|kind| **kind == picture).and_then(|_| self.desk.kept.shared(&one.room, &one.id, &one.name));
            let shown = shown.map(|at| format!("{posted}{}", at.to_string_lossy().replace('\\', "/").trim_start_matches('/'))).unwrap_or_default();
            PRecord::new(MEMORY, &one.name, &note(one.size, &one.place), MEMORY).with(PICTURE, &shown).with(TAG, &tag_of(&one.name, &one.kind)).with(OPEN, &format!("{LINK}{}", one.open))
        }).collect()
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
        if kind == MEMORY && !self.desk.kept.guest() {
            return Some(self.memory());
        }
        // What was picked for the open room and not sent yet.
        if kind == super::room::PICK {
            return Some(self.picked());
        }
        // The open room's own talk, though nothing was said in it yet.
        if [super::room::MESSAGE, super::room::LINE].contains(&kind) {
            return Some(self.talk(kind));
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
        if kind == ROOM {
            return self.open_room();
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
        // One the person began, or one the site itself has with somebody.
        let person = self.desk.direct_with(&open).or_else(|| self.desk.plate(&open).map(|plate| plate.with).filter(|with| !with.is_empty()))?;
        let member = self.desk.site.member(&person)?;
        // Somebody can be rung; the assistant, above, cannot.
        Some(PRecord::new(CHAT, &member.name, &member.state, &member.id).with(INITIAL, &initial(&member.name)).with(CALL, self.desk.text.get("way.call")))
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
