//! The AI assistant ("My AI", Snapchat's pinned conversation): a chat
//! pinned at the top of the chat list (`way/record.rs::chat`) that
//! answers. Its room is a direct room of a reserved id (`ai.id`, so the
//! room is `dm-<id>`); it reuses the room and its stream and bubbles like
//! any conversation (`part/room.rs`, `part/stream.rs`), so a message
//! written in it shows as a bubble and gets a reply as a bubble back.
//!
//! What it says is the `Responder`'s. For now that is `Echo`, a stub that
//! says back what it heard, by a line of `data/text.tsv`; a real model is
//! wired later by giving the desk another `Responder`, the way the call
//! engine is given one (`app.rs`). No provider and no key are named here
//! or kept on the desk.

use super::Desk;
use crate::part::page::DIRECT;
use crate::site::Message;

/// The rows of `data/text.tsv` the assistant is named and answers by.
const ID: &str = "ai.id";
const NAME: &str = "ai.name";
const NOTE: &str = "ai.note";
const ICON: &str = "ai.icon";

/// Something that answers the person in the assistant's room. The seam a
/// real model is wired behind: it is given the room's talk and the latest
/// message, and says what the assistant says back; nothing of a provider
/// or a key is in the trait.
pub trait Responder {
    /// What the assistant says, given the room's talk so far (the oldest
    /// first) and the latest message written to it. `None` says nothing.
    fn reply(&self, said: &[Message], latest: &str) -> Option<String>;
}

/// The stub: it says back what it heard, filling `data/text.tsv`'s
/// `ai.echo` with the latest message, so the seam runs end to end without
/// a model. A real `Responder` takes its place with no change here.
pub struct Echo {
    echo: String,
}

impl Echo {
    pub fn new(echo: &str) -> Echo {
        Echo { echo: echo.to_string() }
    }
}

impl Responder for Echo {
    fn reply(&self, _said: &[Message], latest: &str) -> Option<String> {
        Some(latest.trim()).filter(|said| !said.is_empty()).map(|said| self.echo.replace("{text}", said))
    }
}

impl Desk {
    /// The assistant's reserved id, what it is called, the line under its
    /// name in the chat list, and the mark it is drawn with.
    pub fn ai_id(&self) -> String {
        self.text.get(ID).to_string()
    }

    pub fn ai_name(&self) -> String {
        self.text.get(NAME).to_string()
    }

    pub fn ai_note(&self) -> String {
        self.text.get(NOTE).to_string()
    }

    pub fn ai_icon(&self) -> String {
        self.text.get(ICON).to_string()
    }

    /// The assistant's room: a direct room of its reserved id.
    pub fn ai_room(&self) -> String {
        format!("{}{}", self.page.id(DIRECT), self.ai_id())
    }

    /// Whether a room is the assistant's.
    pub fn is_ai(&self, room: &str) -> bool {
        room == self.ai_room()
    }

    /// Who said something, by name: the assistant, else a member of the
    /// site, else the id itself. One place names a speaker (`talk.rs`).
    pub fn speaker(&self, id: &str) -> String {
        match id == self.ai_id() {
            true => self.ai_name(),
            false => self.site.member(id).map_or_else(|| id.to_string(), |member| member.name.clone()),
        }
    }

    /// Answer the last thing the person wrote to the assistant's room,
    /// keeping the reply in the room's own document (`talk.rs`) as a
    /// message by the assistant, so it shows as a bubble at once.
    pub fn ai_answer(&self) {
        let said = self.said();
        let latest = said.last().filter(|one| one.who == self.site.me).map(|one| one.text.clone()).unwrap_or_default();
        if let Some(reply) = self.ai.reply(&said, &latest) {
            self.keep_said(&self.ai_id(), &reply, "", None);
        }
    }
}
