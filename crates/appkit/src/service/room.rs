//! A room as the app's server shares it with the people in it (puikit's
//! Phiora, `room.mjs`; the same room the web's pages read through the
//! kit's `room.ts`), for every app: what was said there, what was done to
//! its messages (marks, pins) and who said it; what is sent to say
//! something, send a file to it and carry that, give a mark or pin; and the hosts somebody made that the
//! person is in. The server answers only the people of a room, so what
//! is read here is theirs. Nothing here asks the server: the app asks
//! its own, at the paths given here, and hands the answer back. Every
//! path and name is `data/room.tsv`.

use serde_json::{Map, Value, json};

use super::PTable;

/// The words of a room: its paths and the names in what is sent and
/// answered.
const WORD: &str = include_str!("../data/room.tsv");

/// The rooms of an app's server, by their words.
#[derive(Debug, Clone)]
pub struct PRoom {
    word: PTable,
}

impl Default for PRoom {
    fn default() -> PRoom {
        PRoom { word: PTable::read(WORD) }
    }
}

/// What a room said when it was last read: its messages, oldest first,
/// as rows (`row.` in `data/room.tsv`: id, who wrote it and their name,
/// when, the words, the one it answers); and, by each message's id,
/// what was done to it.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct PHeard {
    pub said: Vec<Value>,
    pub done: Value,
}

/// What to ask of the server: a path, and the body sent there.
pub type PAsk = (String, String);

impl PRoom {
    fn get(&self, name: &str) -> &str {
        self.word.get(name)
    }

    /// Where a room (its name on the line, `app/room`) is read.
    pub fn read(&self, room: &str) -> String {
        self.word.fill("read", "room", room)
    }

    /// What a room's answer says: its messages, each by the name of who
    /// wrote it, and what was done to them. Nothing for an answer that is
    /// not a room's (one that says nothing changed is not).
    pub fn heard(&self, answer: &str) -> Option<PHeard> {
        let answer: Value = serde_json::from_str(answer).ok()?;
        let people = answer[self.get("answer.people")].as_array().cloned().unwrap_or_default();
        let name = |id: &Value| people.iter().find(|one| one[self.get("answer.id")] == *id).map_or(Value::Null, |one| one[self.get("answer.name")].clone());
        let said = answer[self.get("answer.message")].as_array()?.iter().map(|one| {
            let by = &one[self.get("answer.by")];
            let row = [("row.id", one[self.get("answer.id")].clone()), ("row.by", by.clone()), ("row.name", name(by)), ("row.at", one[self.get("answer.at")].clone()), ("row.text", one[self.get("answer.text")].clone()), ("row.reply", one[self.get("answer.reply")].clone()), ("row.media", one[self.get("answer.media")].clone())];
            Value::Object(row.into_iter().map(|(field, value)| (self.get(field).to_string(), value)).collect())
        });
        Some(PHeard { said: said.collect(), done: answer[self.get("answer.mark")].clone() })
    }

    /// Say something in a room: words, answering a message where `reply`
    /// names one. `id` is the message's own, so saying it again is the
    /// same message.
    pub fn say(&self, room: &str, id: &str, words: &str, reply: &str) -> PAsk {
        let mut body = Map::new();
        body.insert(self.get("send.ref").to_string(), json!(id));
        body.insert(self.get("send.text").to_string(), json!(words));
        if !reply.is_empty() {
            body.insert(self.get("send.reply").to_string(), json!(reply));
        }
        (self.word.fill("say", "room", room), Value::Object(body).to_string())
    }

    /// Say something that carries files the person sent to the room
    /// (`send`): each by its id there, with words where there are any.
    pub fn carry(&self, room: &str, id: &str, words: &str, media: &[String], reply: &str) -> PAsk {
        let (path, body) = self.say(room, id, words, reply);
        let mut body: Value = serde_json::from_str(&body).unwrap_or_default();
        body[self.get("send.media")] = json!(media);
        (path, body.to_string())
    }

    /// Where a file is sent to a room: as its body, under its name.
    pub fn send(&self, room: &str, name: &str) -> String {
        let name: String = name.bytes().map(|byte| match byte.is_ascii_alphanumeric() || b"-._~".contains(&byte) {
            true => (byte as char).to_string(),
            false => format!("%{byte:02X}"),
        }).collect();
        self.word.fill("media", "room", room).replace("{name}", &name)
    }

    /// Where a file the room keeps is read, by its id there; `down` as a
    /// download, whatever its kind.
    pub fn file(&self, room: &str, id: &str, down: bool) -> String {
        let path = self.word.fill("file", "room", room).replace("{id}", id);
        match down {
            true => path + self.get("file.down"),
            false => path,
        }
    }

    /// Give a message a mark, or take it back.
    pub fn give(&self, room: &str, message: &str, icon: &str, on: bool) -> PAsk {
        let body = json!({ self.get("send.message"): message, self.get("send.icon"): icon, self.get("send.on"): on });
        (self.word.fill("give", "room", room), body.to_string())
    }

    /// Pin a message, or unpin it, for everyone in the room.
    pub fn pin(&self, room: &str, message: &str, on: bool) -> PAsk {
        let body = json!({ self.get("send.message"): message, self.get("send.on"): on });
        (self.word.fill("pin", "room", room), body.to_string())
    }

    /// Who else gave a message which marks: each icon with how many people
    /// gave it, not counting the person, whose own is theirs.
    pub fn marked(&self, done: &Value, message: &str) -> Vec<(String, u64)> {
        let mark = done[message][self.get("answer.mark")].as_object().cloned().unwrap_or_default();
        let others = |one: &Value| one[self.get("answer.n")].as_u64().unwrap_or(0).saturating_sub(one[self.get("answer.mine")].as_bool().unwrap_or(false) as u64);
        mark.into_iter().map(|(icon, one)| (icon, others(&one))).filter(|(_, n)| *n > 0).collect()
    }

    /// Whether a message is pinned, as the room's people last said;
    /// nothing where none of them said.
    pub fn pinned(&self, done: &Value, message: &str) -> Option<bool> {
        done[message][self.get("answer.pin")].as_bool()
    }

    /// Where the hosts somebody made that the person is in are read, for
    /// an app.
    pub fn mine(&self, app: &str) -> String {
        self.word.fill("host.mine", "app", app)
    }

    /// Those hosts, from what the server answered: each its id, menu
    /// group and rooms, as the web's rail draws them.
    pub fn made(&self, answer: &str) -> Vec<Value> {
        serde_json::from_str::<Value>(answer).ok().and_then(|answer| answer[self.get("host.made")].as_array().cloned()).unwrap_or_default()
    }

    /// Make a host on the server: its menu group and rooms, as the app
    /// keeps them.
    pub fn make(&self, app: &str, host: &Value) -> PAsk {
        (self.word.fill("host.make", "app", app), host.to_string())
    }
}
