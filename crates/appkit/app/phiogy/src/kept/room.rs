//! The room the person is in, as Phiora shares it with the people of
//! it: appkit's `PRoom` (every app's) says what to ask and reads what
//! comes back; here it is asked of this window's Phiora, under the
//! person's session, and what they say, give and pin goes there in
//! order with their other changes. A guest hears nothing, and nothing is
//! read through Phiora's open record list.

use appkit::service::{PAsk, PRoom};
use serde_json::{Value, json};

use super::{Kept, Sent};
use crate::phiora::{Phiora, Verb};

/// What a room says now: its messages as rows, and what was done to
/// them. Nothing where Phiora does not answer.
pub fn hear(phiora: &Phiora, room: &str) -> Option<(Vec<Value>, Value)> {
    let shared = PRoom::default();
    let heard = shared.heard(&phiora.get(&shared.read(room))?)?;
    Some((heard.said, heard.done))
}

impl Kept {
    /// Ask something of Phiora in its own time, in order with the
    /// person's other changes (what they did shows at once from their
    /// own documents; the room is heard again on its next round). Nothing
    /// for a guest, whom Phiora would refuse.
    fn tell(&self, (path, body): PAsk) {
        if self.guest() {
            return;
        }
        self.post.borrow().iter().for_each(|(post, _)| _ = post.send(Sent::Ask(path.clone(), body.clone())));
    }

    /// Say something in a room (its name on the line), answering a
    /// message where `reply` names one. `id` is the message's own.
    pub fn say(&self, room: &str, id: &str, words: &str, reply: &str) {
        self.tell(PRoom::default().say(room, id, words, reply));
    }

    /// Give a message a mark, or take it back.
    pub fn give(&self, room: &str, message: &str, icon: &str, on: bool) {
        self.tell(PRoom::default().give(room, message, icon, on));
    }

    /// Pin a message, or unpin it, for everyone in the room.
    pub fn pin(&self, room: &str, message: &str, on: bool) {
        self.tell(PRoom::default().pin(room, message, on));
    }

    /// Hear a room now, on this thread, and wait for it: for what reads
    /// a room once and is done (`--read`).
    pub fn listen(&self, room: &str) {
        if let Ok(mut want) = self.want.lock() {
            *want = room.to_string();
        }
        if let Some(phiora) = self.phiora.borrow().clone() {
            super::hear(&phiora, room, &self.said);
        }
    }

    /// What was done to the messages of the room the person is in, as
    /// Phiora has it.
    fn done(&self) -> Value {
        self.said.lock().ok().and_then(|said| said.get(super::MARKS).and_then(|all| all.first()).cloned()).unwrap_or_default()
    }

    /// Who else gave a message which marks: each icon with how many
    /// people gave it, not counting the person, whose own is theirs.
    pub fn marked(&self, message: &str) -> Vec<(String, u64)> {
        PRoom::default().marked(&self.done(), message)
    }

    /// Whether a message is pinned, as the room's people last said;
    /// nothing where none of them said.
    pub fn pinned(&self, message: &str) -> Option<bool> {
        PRoom::default().pinned(&self.done(), message)
    }

    /// Make a group room on Phiora, so the people in it read it with the
    /// person: its room, its name and its people, asked in order with
    /// the person's other changes (`data/keep.tsv`, `ask.group`). The
    /// route is not on Phiora yet (TODO.md, "A group room"): until it is,
    /// Phiora refuses it and the group stays the person's own.
    pub fn make_group(&self, app: &str, room: &str, name: &str, member: &[String]) {
        let path = self.word.get("ask.group").replace("{app}", app);
        let body = json!({ self.word.get("group.room"): room, self.word.get("group.name"): name, self.word.get("group.member"): member });
        self.tell((path, body.to_string()));
    }

    /// The hosts somebody made that the person is in, as Phiora has them.
    pub fn made_hosts(&self, app: &str) -> Vec<Value> {
        let shared = PRoom::default();
        self.read(&shared.mine(app)).map(|answer| shared.made(&answer)).unwrap_or_default()
    }

    /// Make a host on Phiora: its menu group and rooms, as the person's
    /// own document keeps them. Why not, where it refused.
    pub fn make_host(&self, app: &str, host: &Value) -> Result<(), String> {
        let (path, body) = PRoom::default().make(app, host);
        let refused = self.word.get("said.message").to_string();
        match self.record(Verb::Post, &path, &body) {
            Some((true, _)) => Ok(()),
            Some((false, text)) => Err(serde_json::from_str::<Value>(&text).ok().and_then(|said| said[&refused].as_str().map(str::to_string)).unwrap_or(text)),
            None => Err(appkit::service::PTable::read(crate::data::MAKE).get("say.nowhere").to_string()),
        }
    }
}
