//! Every call this window was in, kept (the user, 25 November 2026: "each
//! call is recorded"): the room, what it is called and the host it is of,
//! when it began, whether a camera was on, who was in it and how long it
//! lasted, the newest first, in the person's own documents as their
//! friends and hosts are. And every call that rang in the open room and
//! was not joined: missed, with who called (`heed`, each frame of the
//! room). What is kept is that the call was, never what was said or seen
//! in it: nothing of its sound or picture is recorded.

use appkit::service::PTable;
use serde_json::{Value, json};

use super::Desk;
use crate::hour;

/// The person's own document the calls are kept in, and how many it keeps.
pub const CALL: &str = "call";
const MOST: usize = 64;

/// One call, as kept: a past one, or the one going on.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Past {
    pub room: String,
    pub label: String,
    pub host: String,
    /// When it began, as the person reads it, and as a moment.
    pub when: String,
    pub at: u128,
    pub video: bool,
    pub people: Vec<String>,
    pub seconds: u64,
    /// Whether it is still going on (this window is in it).
    pub open: bool,
    /// Whether it rang and was not joined: the people are who called.
    pub missed: bool,
}

impl Past {
    fn read(value: &Value) -> Past {
        let word = |name: &str| value[name].as_str().unwrap_or_default().to_string();
        Past {
            room: word("room"),
            label: word("label"),
            host: word("host"),
            when: word("when"),
            at: value["at"].as_u64().map(u128::from).unwrap_or_default(),
            video: value["video"].as_bool().unwrap_or_default(),
            people: value["people"].as_array().into_iter().flatten().filter_map(Value::as_str).map(str::to_string).collect(),
            seconds: value["seconds"].as_u64().unwrap_or_default(),
            open: value["open"].as_bool().unwrap_or_default(),
            missed: value["missed"].as_bool().unwrap_or_default(),
        }
    }

    fn value(&self) -> Value {
        json!({"room": self.room, "label": self.label, "host": self.host, "when": self.when, "at": self.at as u64, "video": self.video, "people": self.people, "seconds": self.seconds, "open": self.open, "missed": self.missed})
    }

    /// The call as a player card's row (data/listing.tsv `aside.calls`):
    /// its room, when it was, an icon where there is no picture or face,
    /// the picture, who was in it, how long it lasted or that it is on
    /// (`live`, this window is in it now), the face, its level, and Join
    /// to call again, or Leave while it is on.
    pub fn card(&self, text: &PTable, picture: String, face: String, live: bool) -> Vec<String> {
        let icon = match (picture.is_empty() && face.is_empty(), self.video) {
            (false, _) => "",
            (true, true) => "video",
            (true, false) => "phone",
        };
        let line = match self.people.is_empty() {
            true => text.get("call.alone").to_string(),
            false => text.get("call.with").replace("{who}", &self.people.join(", ")),
        };
        let (end, deed) = match (self.missed, self.open && live) {
            (true, _) => (text.get("call.missed").to_string(), "join:phone"),
            (false, true) => (text.get("call.now").to_string(), "leave:phone-off:1"),
            (false, false) => (format!("{}:{:02}", self.seconds / 60, self.seconds % 60), "join:phone"),
        };
        vec![self.room.clone(), self.when.clone(), icon.to_string(), picture, line, end, face, "1".to_string(), deed.to_string()]
    }
}

impl Desk {
    /// Every call kept, the newest first.
    pub fn history(&self) -> Vec<Past> {
        self.kept.get(CALL)[&self.site.app].as_array().into_iter().flatten().map(Past::read).collect()
    }

    fn keep_history(&self, all: &[Past]) {
        let list: Vec<Value> = all.iter().take(MOST).map(Past::value).collect();
        self.kept.put(CALL, &self.site.app, Value::Array(list));
    }

    /// A call in a room, now: its room's name and host, when it is.
    fn call_now(&self, room: &str) -> Past {
        let label = self.plate(room).map(|plate| plate.label).unwrap_or_default();
        let host = self.host_of(room).map(|(_, label)| label).unwrap_or_default();
        Past { room: room.to_string(), label, host, when: hour::now(self.text.get("call.when")), at: hour::fresh(), ..Past::default() }
    }

    /// Keep a call as the newest.
    fn add(&self, one: Past) {
        let mut all = self.history();
        all.insert(0, one);
        self.keep_history(&all);
    }

    /// A call this window began or joined, in a room, now.
    pub fn began(&self, room: &str) {
        self.add(Past { open: true, ..self.call_now(room) });
    }

    /// A call that rang in a room and was not joined, with who called.
    fn missed(&self, room: &str, who: &str) {
        self.add(Past { people: vec![who.to_string()], missed: true, ..self.call_now(room) });
    }

    /// Keep in mind, each frame of the room, who is calling in it: when
    /// the ring stops in the same room before this window joined, the
    /// call was missed.
    pub fn heed(&self) {
        let room = self.room();
        let now = self.ringing().map(|who| (room.clone(), who));
        let was = self.now.rang.replace(now.clone());
        match (was, now) {
            (Some((rang, who)), None) if rang == room && self.calling().is_none() => self.missed(&rang, &who),
            _ => {}
        }
    }

    /// The call this window is in, as it goes on: who is in it (by the
    /// names they call themselves), whether a camera was on, and for how
    /// long; and whether it is over.
    pub fn lasted(&self, people: &[String], video: bool, seconds: u64, over: bool) {
        let mut all = self.history();
        let Some(one) = all.iter_mut().find(|one| one.open) else { return };
        let new: Vec<String> = people.iter().filter(|name| !one.people.contains(name)).cloned().collect();
        one.people.extend(new);
        one.video |= video;
        one.seconds = one.seconds.max(seconds);
        one.open = !over;
        self.keep_history(&all);
    }
}
