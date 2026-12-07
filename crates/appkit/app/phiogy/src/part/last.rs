//! The last word of a conversation, for the direct list, as Snapchat's
//! chat list reads (the user, 7 December 2026): who said it, its first
//! words, how long ago, and how it stands. Sent is mine, on its way to
//! Phiora; delivered is mine, and the room has it; unread is theirs, and
//! I have not opened the room since; opened is theirs, and I have.
//! Whether the other side opened mine Phiora does not say yet
//! (`TODO.md`: a read-receipt route), so opened is what this person has
//! seen. Every room's last word is read from what this window has
//! already (what the person wrote, what Phiora gave of the room, the
//! site's own); none of them is asked for. The words are
//! `data/text.tsv`'s, the sizes `data/theme.tsv`'s.

use appkit::pui::state::PState;
use appkit::service::PTable;
use appkit::theme::PTheme;
use serde_json::Value;

use super::guide::tab::SEEN;
use super::talk::{SENT, moment_of};
use super::{CUT, Desk};
use crate::data;
use crate::hour;
use crate::site::spoken;

/// How a conversation's last word stands.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Stand {
    Sent,
    Delivered,
    Opened,
    Unread,
}

impl Stand {
    /// The row of the words that names it.
    pub fn word(self) -> &'static str {
        match self {
            Stand::Sent => "chat.sent",
            Stand::Delivered => "chat.delivered",
            Stand::Opened => "chat.opened",
            Stand::Unread => "chat.unread",
        }
    }
}

/// The last thing said in a conversation: its id, who said it (by id)
/// and whether that is the person, its words, the moment it was said
/// where this window knows one, and the day the site writes for it
/// where it does not.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Last {
    pub id: String,
    pub who: String,
    pub mine: bool,
    pub text: String,
    pub at: Option<u128>,
    pub day: String,
}

/// The theme's token for how many letters of the last word a row shows.
pub const GLIMPSE: &str = "chat.glimpse";
/// A minute, an hour and a day, in thousandths of a second.
const MINUTE: u128 = 60_000;
const HOUR: u128 = 60 * MINUTE;
const DAY: u128 = 24 * HOUR;

impl Desk {
    /// Whether an id is the person: on the site, or to Phiora.
    fn is_me(&self, id: &str) -> bool {
        id == self.site.me || self.kept.me()[self.kept.word("me.id")].as_str() == Some(id)
    }

    /// A message's words; a picture alone is said to be one.
    fn worded(&self, text: &str, pictured: bool) -> String {
        match (text.is_empty(), pictured) {
            (true, true) => self.text.get("chat.picture").to_string(),
            _ => text.to_string(),
        }
    }

    /// The last thing said in a room: the newest of what the person
    /// wrote there and what Phiora gave of it, else the site's last;
    /// nothing in a room nothing was said in.
    pub fn last(&self, room: &str) -> Option<Last> {
        let key = PTable::read(data::SITE);
        let store = self.key(room);
        let text = |row: &Value, name: &str| row[name].as_str().unwrap_or_default().to_string();
        let own: Vec<Last> = self.kept.get(SENT).get(&store).and_then(Value::as_array).cloned().unwrap_or_default().iter().map(|row| {
            let one = spoken(row, &key);
            Last { at: Some(moment_of(&one.id)), text: self.worded(&one.text, !one.image.is_empty()), id: one.id, who: one.who, mine: true, day: String::new() }
        }).collect();
        // What Phiora gave, but for what this window has from the person already.
        let heard: Vec<Last> = self.kept.overheard(&store).into_iter().filter(|row| !own.iter().any(|one| one.id == text(row, "ref"))).map(|row| {
            let (id, who) = (text(&row, "ref"), text(&row, "ownerId"));
            let at = row["at"].as_u64().map_or_else(|| moment_of(&id), u128::from);
            let pictured = row["media"].as_array().is_some_and(|media| !media.is_empty());
            Last { mine: self.is_me(&who), text: self.worded(&text(&row, "text"), pictured), id, who, at: Some(at), day: String::new() }
        }).collect();
        let mut all: Vec<Last> = own.into_iter().chain(heard).collect();
        all.sort_by_key(|one| one.at);
        let site = || {
            let one = self.plate(room)?.message.last().cloned()?;
            Some(Last { id: one.id.clone(), mine: self.is_me(&one.who), who: one.who.clone(), text: self.worded(&one.text, !one.image.is_empty()), at: None, day: one.day.clone() })
        };
        all.pop().or_else(site)
    }

    /// The first words of a message, as many letters as the theme says,
    /// cut at a word and ended with the cut mark.
    pub fn glimpse(&self, text: &str) -> String {
        let most = self.size(GLIMPSE) as usize;
        if text.chars().count() <= most {
            return text.to_string();
        }
        let mut out = String::new();
        for word in text.split_whitespace() {
            if out.chars().count() + word.chars().count() + 1 > most {
                break;
            }
            out = format!("{out} {word}").trim_start().to_string();
        }
        format!("{out}{}", self.look.word(CUT).unwrap_or_default())
    }

    /// How long ago it was said, in the words of the theme; the day the
    /// site writes where this window knows no moment.
    pub fn ago(&self, last: &Last) -> String {
        let Some(at) = last.at else { return last.day.clone() };
        let since = hour::moment().saturating_sub(at);
        match since {
            since if since < MINUTE => self.text.get("ago.now").to_string(),
            since if since < HOUR => self.text.fill("ago.minute", "n", &(since / MINUTE).to_string()),
            since if since < DAY => self.text.fill("ago.hour", "n", &(since / HOUR).to_string()),
            since => self.text.fill("ago.day", "n", &(since / DAY).to_string()),
        }
    }

    /// When the person last opened a room, as the guide keeps it.
    fn seen(&self, room: &str) -> f64 {
        self.get(&format!("{SEEN}/{}", self.key(room))).parse().unwrap_or_default()
    }

    /// Whether something waits in a room: what the site says waits, or
    /// a last word of somebody else's said since the person last opened
    /// it. Never the room that is open, which is being read.
    pub fn waits(&self, room: &str) -> bool {
        let unseen = |last: Last| !last.mine && last.at.is_some_and(|at| at as f64 > self.seen(room));
        room != self.room() && (self.waiting(room) > 0 || self.last(room).is_some_and(unseen))
    }

    /// How a room's last word stands.
    pub fn stand_of(&self, room: &str, last: &Last) -> Stand {
        let delivered = || self.kept.overheard(&self.key(room)).iter().any(|row| row["ref"].as_str() == Some(last.id.as_str()));
        match (last.mine, last.at.is_none() || delivered(), self.waits(room)) {
            (true, true, _) => Stand::Delivered,
            (true, false, _) => Stand::Sent,
            (false, _, true) => Stand::Unread,
            (false, _, false) => Stand::Opened,
        }
    }

    /// How a room's last word stands and how long ago it was said, in
    /// one line; that nothing was said where nothing was.
    pub fn when(&self, room: &str, last: Option<&Last>) -> String {
        match last {
            Some(last) => self.text.get("chat.when").replace("{status}", self.text.get(self.stand_of(room, last).word())).replace("{ago}", &self.ago(last)),
            None => self.text.get("chat.none").to_string(),
        }
    }

    /// How many rooms something waits in: every room of the rail, and
    /// every conversation the person began.
    pub fn tally(&self) -> usize {
        let mut room: Vec<String> = self.rail().into_iter().flat_map(|(_, rung)| rung).map(|rung| rung.id).collect();
        room.extend(self.begun().iter().map(|person| self.direct_room(person)));
        room.sort();
        room.dedup();
        room.iter().filter(|room| self.waits(room)).count()
    }
}
