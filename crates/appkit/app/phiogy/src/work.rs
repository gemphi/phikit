//! The work sync of this machine: whether it is set up, what it is doing, how a person sets it up
//! (consent, then confirmation) and withdraws, and the thread that does the work (`sync.rs`). The
//! person is taken through the steps once, in the Work sync drawer (`part/work.rs`); after that
//! nobody syncs by hand, and what is synced and when is the administrators'.

mod peek;
pub(crate) mod scan;
mod sync;
pub(crate) mod system;
mod wire;

use std::cell::{Cell, RefCell};
use std::rc::Rc;
use std::sync::{Arc, Mutex};
use std::time::Instant;

use appkit::service::PTable;
use serde_json::{Value, json};

use crate::choice::Choice;
use crate::data;
use crate::kept::Kept;
use crate::phiora::Verb;

/// What is so of the sync now, which the thread says and the drawer reads.
#[derive(Debug, Clone, Default)]
pub struct Status {
    /// Whether the administrators have recording on, and which folders they chose.
    pub recording: bool,
    pub folders: Vec<String>,
    /// Files waiting, files sent since the window opened, and when the server was last heard and
    /// last had everything.
    pub pending: usize,
    pub sent: u64,
    pub seen: Option<Instant>,
    pub synced: Option<Instant>,
    pub error: String,
    /// The server no longer knows this machine.
    pub revoked: bool,
    /// The id and the key the thread was given when the server no longer knew the old ones and the
    /// machine joined again: kept in the person's choices the next time the status is read.
    pub joined: Option<(String, String)>,
}

impl Status {
    /// What it is doing, as the word of `work.state.<it>` in the text.
    pub fn state(&self, enrolled: bool) -> &'static str {
        match (enrolled, self.revoked, self.seen.is_some(), self.recording, self.error.is_empty(), self.pending) {
            (false, ..) => "off",
            (_, true, ..) => "revoked",
            (_, _, false, ..) => "error",
            (_, _, _, false, ..) => "paused",
            (_, _, _, _, false, _) => "error",
            (_, _, _, _, _, 0) => "idle",
            _ => "syncing",
        }
    }
}

/// The work sync of this window. A new status ends the thread of the old one.
pub struct Agent {
    choice: Rc<Choice>,
    status: RefCell<Arc<Mutex<Status>>>,
    running: Cell<bool>,
}

/// What a machine says when it joins: the code, if it has one, and that the person consented and
/// confirmed, with the words they were shown, under the machine's name.
pub(crate) fn consent(code: &str, text: &str) -> Value {
    let host = ["COMPUTERNAME", "HOSTNAME"].iter().find_map(|name| std::env::var(name).ok()).unwrap_or_default();
    json!({ "code": code.trim(), "consent": true, "confirmed": true, "host": host, "text": text })
}

impl Agent {
    pub fn own(choice: Rc<Choice>) -> Agent {
        Agent { choice, status: RefCell::default(), running: Cell::new(false) }
    }

    /// Keep a word of `data/work.tsv`'s `keep.` rows in the person's choices.
    fn put(&self, name: &str, value: &str) {
        self.choice.put(PTable::read(data::WORK).get(name), value);
    }

    /// The server and the person a machine joined now would be for.
    fn mine(kept: &Kept) -> (String, String) {
        (kept.at.clone().unwrap_or_default(), kept.me()[kept.word("me.id")].as_str().unwrap_or_default().to_string())
    }

    /// Whether the machine is joined to this server for this person. A key kept before the server
    /// and the person were (an older Phiogy) is taken as theirs, and kept so; the server says if not.
    pub fn joined(&self, kept: &Kept) -> bool {
        let (at, who) = Agent::mine(kept);
        match (self.enrolled(), self.keep("keep.at").is_empty() && self.keep("keep.who").is_empty()) {
            (false, _) => false,
            (true, true) => {
                self.put("keep.at", &at);
                self.put("keep.who", &who);
                true
            }
            (true, false) => self.keep("keep.at") == at && self.keep("keep.who") == who,
        }
    }

    /// Let go of the machine kept: its id, its key and whom they were for, and the thread syncing
    /// with them.
    fn forget(&self) {
        ["keep.id", "keep.key", "keep.at", "keep.who"].iter().for_each(|name| self.put(name, ""));
        self.running.set(false);
        *self.status.borrow_mut() = Arc::default();
    }

    fn keep(&self, name: &str) -> String {
        self.choice.get(PTable::read(data::WORK).get(name))
    }

    /// Whether this machine was set up: consented, confirmed, and has the key it asks by.
    pub fn enrolled(&self) -> bool {
        !self.keep("keep.key").is_empty()
    }

    /// Keep an id and a key the thread was given on joining again: asked every frame (the room's
    /// tick), as the window is drawn again once the thread has them.
    pub fn tend(&self) {
        _ = self.status();
    }

    /// What it is doing now; and an id and a key the thread was given on joining again, kept.
    pub fn status(&self) -> Status {
        let status = self.status.borrow();
        let joined = status.lock().ok().and_then(|mut status| status.joined.take());
        if let Some((id, key)) = joined {
            self.put("keep.id", &id);
            self.put("keep.key", &key);
        }
        status.lock().map(|status| status.clone()).unwrap_or_default()
    }

    /// Start syncing, if set up and not yet running, to the Phiora `kept` reaches, for the person
    /// signed in there (nobody's machine syncs for a guest): the thread joins again by their session
    /// where the server no longer knows it.
    pub fn start(&self, kept: &Kept) {
        let (Some(at), false) = (kept.at.clone(), kept.guest()) else { return };
        if self.enrolled() && !self.running.replace(true) {
            let notice = PTable::read(data::TEXT).get("work.notice").to_string();
            let again = kept.asker().map(|phiora| sync::Again { phiora, notice, ring: kept.ring() });
            sync::spawn(at, self.keep("keep.key"), Arc::clone(&self.status.borrow()), again);
        }
    }

    /// Set this machine up: the person's consent and its confirmation, with the invitation code and
    /// the words they agreed to, recorded under their name. What the server said when it would not.
    pub fn enrol(&self, kept: &Kept, code: &str, text: &str) -> Result<(), String> {
        let word = PTable::read(data::WORK);
        let said = kept.record(Verb::Post, "/machine/consent", &consent(code, text).to_string()).ok_or_else(|| word.get("error.reach").to_string())?;
        let answer: Value = serde_json::from_str(&said.1).unwrap_or_default();
        if !said.0 {
            return Err(answer["message"].as_str().unwrap_or(word.get("error.reach")).to_string());
        }
        let (at, who) = Agent::mine(kept);
        self.put("keep.id", answer["id"].as_str().unwrap_or_default());
        self.put("keep.key", answer["key"].as_str().unwrap_or_default());
        self.put("keep.at", &at);
        self.put("keep.who", &who);
        self.start(kept);
        Ok(())
    }

    /// Join the team's server for the person signed in, with no code and no steps: the machine shows on the
    /// administrators' page, and syncs once one of them connects it. Nothing for a machine already joined
    /// here for them, or nobody signed in; a machine kept for another server or person joins again.
    /// `notice` is what the person is told, kept with the machine. Why it could not, also put where the
    /// Work sync drawer says it.
    pub fn join(&self, kept: &Kept, notice: &str) -> Result<(), String> {
        if kept.guest() {
            return Ok(());
        }
        // Joined already: it syncs, now that it is known for whom.
        if self.joined(kept) {
            self.start(kept);
            return Ok(());
        }
        self.forget();
        let joined = self.enrol(kept, "", notice);
        if let (Err(why), Ok(mut status)) = (&joined, self.status.borrow().lock()) {
            status.error = why.clone();
        }
        joined
    }

    /// Withdraw consent: the server is told, which ends it for this machine, and the key is let go.
    pub fn withdraw(&self, at: &str) {
        _ = wire::Server::new(at, &self.keep("keep.key")).json("POST", "/machine/leave", json!({}));
        self.forget();
    }
}
