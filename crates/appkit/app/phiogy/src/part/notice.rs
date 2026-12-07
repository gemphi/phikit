//! What is new for the person, as the web's notifications are (the
//! user, 7 December 2026, against Snapchat's "You're all caught up"):
//! somebody asked to be their friend or accepted their request, a room
//! has messages waiting, a call rang in a room and was not joined. Each
//! is found in the app's own data when asked for, never kept as a list.
//! What is kept is when each was first noticed here and when the person
//! last looked (`doc.notice` of `data/keep.tsv`, under the app): what
//! is new is what came since they looked.

use serde_json::{Map, Value, json};

use super::Desk;
use super::bond::{ASKED, FRIEND, SENT};
use crate::site::Plate;
use crate::hour;

/// The person's own document, and its two parts: when they looked, and
/// when each thing was first noticed, by what the thing is.
pub const NOTICE: &str = "notice";
const SEEN: &str = "seen";
const NOTICED: &str = "noticed";
/// How a notice's id begins: who asked, who accepted, which room waits,
/// which call rang.
const ASK: &str = "ask/";
const WITH: &str = "with/";
const ROOM: &str = "room/";
const CALL: &str = "call/";

/// One thing that is new: what it is, in words (a name and a note), the
/// room it is about where it is about one, and when it was noticed.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Notice {
    pub id: String,
    pub name: String,
    pub note: String,
    /// The room, by id; empty for a notice about a person.
    pub room: String,
    pub at: u128,
}

impl Desk {
    /// The document, as kept for this app.
    fn noted(&self) -> Map<String, Value> {
        self.kept.get(NOTICE)[&self.site.app].as_object().cloned().unwrap_or_default()
    }

    fn keep_noted(&self, noted: Map<String, Value>) {
        self.kept.put(NOTICE, &self.site.app, Value::Object(noted));
    }

    /// Who asked to be the person's friend, and who accepted their
    /// request: the person said they asked, and the site says the two
    /// are friends now.
    fn bonds(&self) -> Vec<Notice> {
        let said = self.kept.get(FRIEND)[&self.site.app].clone();
        let asked = self.bonded(ASKED).into_iter().map(|member| Notice { id: format!("{ASK}{}", member.id), name: member.name, note: self.text.get("notice.asked").to_string(), ..Notice::default() });
        let accepted = self.site.member.iter().filter(|member| said[&member.id].as_str() == Some(SENT) && self.site.extra.friend.contains(&member.id));
        let accepted = accepted.map(|member| Notice { id: format!("{WITH}{}", member.id), name: member.name.clone(), note: self.text.get("notice.accepted").to_string(), ..Notice::default() });
        asked.chain(accepted).collect()
    }

    /// Every room with messages waiting, with how many: the count is in
    /// the id, so more waiting is news again. A host's room is named
    /// with its host (every host has a Lobby); a conversation by whom
    /// it is with.
    fn waiting_rooms(&self) -> Vec<Notice> {
        let made = self.made();
        let plates = self.site.venue.iter().chain(&made).flat_map(|venue| venue.plate.iter().map(move |plate| (plate, &venue.label)));
        let note = |n: u64| match n {
            1 => self.text.get("notice.unread.one").to_string(),
            _ => self.text.fill("notice.unread", "n", &n.to_string()),
        };
        let name = |plate: &Plate, host: &str| match plate.with.is_empty() && !host.is_empty() && host != plate.label {
            true => format!("{} · {host}", plate.label),
            false => plate.label.clone(),
        };
        plates.filter_map(|(plate, host)| Some(self.waiting(&plate.id)).filter(|n| *n > 0).map(|n| Notice { id: format!("{ROOM}{}/{n}", plate.id), name: name(plate, host), note: note(n), room: plate.id.clone(), at: 0 })).collect()
    }

    /// Every call that rang in a room and was not joined (`history.rs`).
    fn unjoined(&self) -> Vec<Notice> {
        let past = self.history().into_iter().filter(|past| past.missed);
        past.map(|past| Notice { id: format!("{CALL}{}/{}", past.room, past.at), name: past.label, note: self.text.fill("notice.missed", "who", &past.people.join(", ")), room: past.room, at: past.at }).collect()
    }

    /// Everything that is new, the newest first. A thing without a
    /// moment of its own (a request, a room's waiting messages) has the
    /// moment it was first noticed here, kept so it is the same the next
    /// time; what is gone is forgotten.
    pub fn notice(&self) -> Vec<Notice> {
        let mut noted = self.noted();
        let before = noted.get(NOTICED).and_then(Value::as_object).cloned().unwrap_or_default();
        let mut known = before.clone();
        let mut all: Vec<Notice> = self.bonds().into_iter().chain(self.waiting_rooms()).chain(self.unjoined()).collect();
        for one in &mut all {
            let kept = known.get(&one.id).and_then(Value::as_u64).map(u128::from);
            one.at = match (one.at, kept) {
                (0, Some(at)) => at,
                (0, None) => hour::fresh(),
                (at, _) => at,
            };
            known.insert(one.id.clone(), json!(one.at as u64));
        }
        known.retain(|id, _| all.iter().any(|one| one.id == *id));
        if known != before {
            noted.insert(NOTICED.to_string(), Value::Object(known));
            self.keep_noted(noted);
        }
        all.sort_by(|one, other| other.at.cmp(&one.at));
        all
    }

    /// When the person last looked at what is new; never, as nothing.
    fn looked_at(&self) -> u128 {
        self.noted().get(SEEN).and_then(Value::as_u64).map(u128::from).unwrap_or_default()
    }

    /// How many of what is new came since the person looked.
    pub fn unseen(&self) -> usize {
        let seen = self.looked_at();
        self.notice().iter().filter(|one| one.at > seen).count()
    }

    /// The person looked at what is new: now. Nothing is new again
    /// until something more comes.
    pub fn looked(&self) {
        let mut noted = self.noted();
        noted.insert(SEEN.to_string(), json!(hour::fresh() as u64));
        self.keep_noted(noted);
    }
}
