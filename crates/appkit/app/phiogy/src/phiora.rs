//! Phiora, asked as a page asks it: the server that keeps every app's
//! records and every person's own documents
//! (`puikit/app/phiora-server`). The window asks it first for its own
//! document, and reads its files where Phiora does not answer, as the
//! web does (`loadApp` in `puikit/app/phi-kit/src/data.ts`); and what a
//! person writes, marks and pins is kept there under their session, as
//! a page keeps it (`persisted` in `api.ts`).
//!
//! It is asked over HTTP: plainly on this machine, over TLS on the
//! app's server (`https://phiegg.com/api`, net.rs), where everything is
//! asked under its place's path. Where it is, how long it is waited for
//! and every word of an ask are `data/phiora.tsv`.
//!
//! The wire is kept open after an answer and the next ask goes over it:
//! over the internet reaching Phiora and its TLS cost more than most
//! answers do. Each copy of a Phiora has a wire of its own, so a thread
//! that asks never waits for another's answer.

use std::io::{BufReader, ErrorKind, Write};
use std::sync::Mutex;
use std::time::Duration;

use appkit::service::PTable;

use crate::data;
use crate::net::{self, Place, Wire, head, reach};

/// The wire an answer came over, kept for the next ask. A copy of it
/// starts with none: a wire is never shared.
#[derive(Default)]
struct Held(Mutex<Option<BufReader<Wire>>>);

impl Held {
    fn take(&self) -> Option<BufReader<Wire>> {
        self.0.lock().ok()?.take()
    }

    fn keep(&self, wire: BufReader<Wire>) {
        if let Ok(mut held) = self.0.lock() {
            *held = Some(wire);
        }
    }
}

impl Clone for Held {
    fn clone(&self) -> Held {
        Held::default()
    }
}

impl std::fmt::Debug for Held {
    fn fmt(&self, out: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        out.write_str("Held")
    }
}

/// Why an ask came to nothing: the wire kept from before had been let go
/// (it may be asked again on a new one), or it failed (it may not: it
/// may have been done).
enum Fault {
    Gone,
    Failed,
}

/// The kinds of ask `data/phiora.tsv` has a head for: it reads (`Get`), keeps
/// a document (`Put`), asks for something to be done or a record made
/// (`Post`), changes a record (`Patch`) or takes one away (`Delete`); sends
/// a file as it is (`Send`) or reads one, whatever it is (`Fetch`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Verb {
    Get,
    Put,
    Post,
    Patch,
    Delete,
    Send,
    Fetch,
}

impl Verb {
    pub const ALL: [Verb; 7] = [Verb::Get, Verb::Put, Verb::Post, Verb::Patch, Verb::Delete, Verb::Send, Verb::Fetch];

    /// The name of its rows in `data/phiora.tsv`.
    fn row(self) -> &'static str {
        match self {
            Verb::Get => "get",
            Verb::Put => "put",
            Verb::Post => "post",
            Verb::Patch => "patch",
            Verb::Delete => "delete",
            Verb::Send => "send",
            Verb::Fetch => "fetch",
        }
    }
}

/// Phiora at a place.
#[derive(Debug, Clone)]
pub struct Phiora {
    /// Where it is, as it was given (`localhost:4300`,
    /// `https://phiegg.com/api`).
    pub at: String,
    place: Place,
    /// Who is asking, as Phiora knows them: the session it gave.
    pub cookie: String,
    word: PTable,
    line: Vec<(String, String)>,
    speak: String,
    held: Held,
}

/// What Phiora answered: its status, the lines of its head, its words.
type Answer = (String, Vec<String>, String);
/// The same, what follows its head as it came.
pub type Bytes = (String, Vec<String>, Vec<u8>);

impl Phiora {
    /// What the window calls itself, with the system it runs on by the
    /// name Phiora reads (`data/phiora.tsv` `agent`, `system.*`).
    fn agent(&self) -> String {
        let system = self.word.get(&format!("system.{}", std::env::consts::OS));
        self.word.get("agent").replace("{system}", system)
    }

    /// Phiora where the command line said, or the system's setting, or
    /// on the app's server, in that order. Nobody, when the place is the
    /// word for none.
    pub fn own(given: Option<String>) -> Option<Phiora> {
        let word = PTable::read(data::PHIORA);
        let set = std::env::var(word.get("given")).ok().filter(|place| !place.trim().is_empty());
        let place = given.or(set).unwrap_or_else(|| crate::Phiogy::server("server.phiora"));
        let at = place.trim().trim_end_matches('/');
        (!at.is_empty() && at != word.get("none")).then(|| Phiora::at(at))
    }

    /// The name the session this Phiora gave is kept under in the person's folder (`data/keep.tsv`): the app's own
    /// server's under `session`, any other's (a test one on this machine, `--local`, `--phiora`) under a name of its
    /// own, so a window on a test Phiora never takes the place of the person's session on the real one.
    pub fn kept_as(&self, word: &PTable) -> String {
        let place = self.at.chars().map(|c| match c.is_ascii_alphanumeric() {
            true => c,
            false => '-',
        });
        match self.at == crate::Phiogy::server("server.phiora").trim_end_matches('/') {
            true => word.get("session").to_string(),
            false => word.get("session.other").replace("{place}", place.collect::<String>().trim_matches('-')),
        }
    }

    /// Phiora at that place, asked by nobody it knows yet.
    pub fn at(at: &str) -> Phiora {
        let line = data::row(data::PHIORA).into_iter().filter(|cell| Verb::ALL.iter().any(|verb| verb.row() == cell[0])).filter_map(|cell| Some((cell[0].to_string(), cell.get(1)?.to_string())));
        Phiora { at: at.trim_end_matches('/').to_string(), place: Place::read(at), cookie: String::new(), word: PTable::read(data::PHIORA), line: line.collect(), speak: PTable::read(data::LINE).get("speak").to_string(), held: Held::default() }
    }

    /// How long it is waited for: a Phiora over the internet the longer.
    fn time(&self, name: &str) -> Duration {
        self.place.patience(Duration::from_millis(self.word.get(name).parse().unwrap_or_default()))
    }

    /// Ask one thing, and read all of the answer. Nothing when Phiora is
    /// not there, or takes longer than it is waited for.
    fn ask(&self, verb: Verb, path: &str, body: &str) -> Option<Answer> {
        let (status, said, body) = self.ask_bytes(verb, path, "", body.as_bytes(), &mut |_| ())?;
        Some((status, said, String::from_utf8(body).ok()?))
    }

    /// Ask one thing with a body of any kind (`kind` is its type, for a
    /// `Send`), saying how far the body has gone (0 to 1) as it goes, and
    /// read all of the answer as it came.
    pub(crate) fn ask_bytes(&self, verb: Verb, path: &str, kind: &str, body: &[u8], told: &mut dyn FnMut(f32)) -> Option<Bytes> {
        let row = verb.row();
        let path = format!("{}{path}", self.place.base);
        let fill = |line: &str| line.replace("{path}", &path).replace("{speak}", &self.speak).replace("{host}", &self.place.authority()).replace("{agent}", &self.agent()).replace("{cookie}", &self.cookie).replace("{length}", &body.len().to_string()).replace("{type}", kind);
        let lines = self.line.iter().filter(|(known, _)| known == row).map(|(_, line)| fill(line) + "\r\n");
        let asked = lines.collect::<String>() + "\r\n";
        // An ask that carries a body of its own is waited for the longer:
        // Phiora takes and keeps every byte before it answers.
        let patience = self.time(match body.is_empty() {
            true => "answer",
            false => "carry",
        });
        // Over the wire kept from the last answer, told this ask's own
        // patience; where the server let that go while it waited, over a
        // new one.
        let kept = self.held.take().map(|wire| {
            _ = wire.get_ref().set_read_timeout(Some(patience));
            self.over(wire, asked.as_bytes(), body, told)
        });
        match kept {
            Some(Ok(answer)) => Some(answer),
            Some(Err(Fault::Failed)) => None,
            Some(Err(Fault::Gone)) | None => self.over(self.wire(patience)?, asked.as_bytes(), body, told).ok(),
        }
    }

    /// A new wire to Phiora, which waits that long for its answer.
    fn wire(&self, patience: Duration) -> Option<BufReader<Wire>> {
        let wire = reach(&self.place, self.time("wait")).ok()?;
        wire.set_read_timeout(Some(patience)).ok()?;
        Some(BufReader::new(wire))
    }

    /// Send an ask over a wire and read its answer; the wire is kept for
    /// the next one unless the server said it ends it, or did not say
    /// where its answer ends.
    fn over(&self, mut wire: BufReader<Wire>, asked: &[u8], body: &[u8], told: &mut dyn FnMut(f32)) -> Result<Bytes, Fault> {
        wire.get_mut().write_all(asked).map_err(|_| Fault::Gone)?;
        // The body a piece at a time, saying how far it has gone; a wire
        // that fails after the first piece failed the ask (it may be taken).
        let piece = self.word.get("piece").parse::<usize>().unwrap_or(1).max(1);
        for (at, part) in body.chunks(piece).enumerate() {
            wire.get_mut().write_all(part).map_err(|_| if at == 0 { Fault::Gone } else { Fault::Failed })?;
            told(((at * piece + part.len()) as f32 / body.len() as f32).min(1.0));
        }
        let (status, said) = match head(&mut wire) {
            Ok((status, _)) if status.is_empty() => return Err(Fault::Gone),
            Ok(answer) => answer,
            Err(error) if matches!(error.kind(), ErrorKind::TimedOut | ErrorKind::WouldBlock) => return Err(Fault::Failed),
            Err(_) => return Err(Fault::Gone),
        };
        // An answer that is only its head (a document kept) has no body to read.
        let body = match status == self.word.get("kept") {
            true => Vec::new(),
            false => net::body(&mut wire, &said).ok_or(Fault::Failed)?,
        };
        let ends = net::named(&said, self.word.get("connection")).is_some_and(|how| how == self.word.get("close"));
        if !ends && (net::framed(&said) || status == self.word.get("kept")) {
            self.held.keep(wire);
        }
        Ok((status, said, body))
    }

    /// What Phiora answers a path with. Nothing when it is not there,
    /// when it refuses, and when it takes longer than it is waited for.
    pub fn get(&self, path: &str) -> Option<String> {
        self.ask(Verb::Get, path, "").filter(|(status, ..)| status == self.word.get("fine")).map(|(.., body)| body)
    }

    /// An app's own document, as Phiora composes it from its records.
    pub fn app(&self, key: &str) -> Option<String> {
        self.get(&self.word.get("app").replace("{key}", key))
    }

    /// Whether Phiora answers at all, whatever it says: one that refuses a members' app to somebody it does not know
    /// yet is still where they sign in.
    pub fn answers(&self) -> bool {
        self.ask(Verb::Get, self.word.get("me"), "").is_some()
    }

    /// Be somebody to Phiora: with the session it gave before, or a new
    /// one, which it gives whoever asks who they are. Who they are, as
    /// it says it; nothing when it does not answer.
    pub fn enter(&mut self) -> Option<String> {
        let (status, said, me) = self.ask(Verb::Get, self.word.get("me"), "")?;
        // A session it no longer knows is answered with another.
        let given = said.iter().filter_map(|line| line.split_once(':')).find(|(name, _)| name.trim().eq_ignore_ascii_case(self.word.get("session")));
        given.and_then(|(_, value)| value.split(';').next()).into_iter().for_each(|cookie| self.cookie = cookie.trim().to_string());
        (status == self.word.get("fine") && !self.cookie.is_empty()).then_some(me)
    }

    /// Who the one asking is, as Phiora says it.
    pub fn me(&self) -> Option<String> {
        self.get(self.word.get("me"))
    }

    /// One of the person's own documents; nothing for one never kept.
    pub fn state(&self, name: &str) -> Option<String> {
        self.get(&self.word.get("state").replace("{name}", name))
    }

    /// Keep one of the person's own documents. `false` when Phiora did
    /// not take it.
    pub fn keep(&self, name: &str, document: &str) -> bool {
        let taken = self.ask(Verb::Put, &self.word.get("state").replace("{name}", name), document);
        taken.is_some_and(|(status, ..)| [self.word.get("fine"), self.word.get("kept")].contains(&status.as_str()))
    }

    /// Ask for something to be done, and hear the answer: whether
    /// Phiora did it, and what it said. Nothing when it is not there.
    pub fn said(&self, path: &str, body: &str) -> Option<(bool, String)> {
        self.ask(Verb::Post, path, body).map(|(status, _, said)| (status == self.word.get("fine"), said))
    }

    /// Ask for something to be done: a body sent to a path. `false`
    /// when Phiora did not do it.
    pub fn post(&self, path: &str, body: &str) -> bool {
        self.ask(Verb::Post, path, body).is_some_and(|(status, ..)| status == self.word.get("fine"))
    }

    /// Make, change or take away a record (`/tree/item`): the kind of
    /// ask (`post`, `patch` or `delete`), its path and its body. Whether
    /// Phiora did it, and what it said; nothing when it is not there.
    pub fn record(&self, verb: Verb, path: &str, body: &str) -> Option<(bool, String)> {
        let done = [self.word.get("fine"), self.word.get("made")];
        self.ask(verb, path, body).map(|(status, _, said)| (done.contains(&status.as_str()), said))
    }
}