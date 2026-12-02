//! Phione, served: it listens where `data/serve.tsv` says, gives every
//! caller a thread, and answers the routes of `data/route.tsv`. A letter
//! needs the word Phiora sends; seeing or changing the mail server needs
//! the administrators' word (`data/change.tsv`); with a word not set,
//! nobody is answered on its routes. The mail server is live: a change
//! taken is the one the next letter goes through. An app's crash report
//! comes with Phiora's word too, and is kept by day (`crash.rs`). Plain HTTP on the
//! standard library's sockets: only this machine reaches it.

use std::io::{Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::sync::{Arc, RwLock};
use std::thread::JoinHandle;
use std::time::{Duration, Instant};

use chrono::Utc;
use serde_json::{Value, json};

use crate::look;
use crate::change;
use crate::code::{self, CodeBook};
use crate::crash;
use crate::refused::Refused;
use crate::secret::same;
use crate::letter::{self, Letter, address};
use crate::set::{Mail, Set};
use crate::smtp;

/// The most bytes a request's head may have.
const HEAD: usize = 16 * 1024;

/// Phione, listening.
pub struct Door {
    pub at: SocketAddr,
    taking: JoinHandle<()>,
}

/// What every caller's thread shares: the settings, and the mail server
/// as it is now.
struct Live {
    set: Set,
    mail: RwLock<Mail>,
    /// The codes mailed and not yet used.
    code: CodeBook,
}

impl Door {
    /// Listen where the settings say (port 0: wherever the system gives).
    pub fn open(set: Set) -> std::io::Result<Door> {
        let listener = TcpListener::bind((set.serve.host.as_str(), set.serve.port))?;
        let at = listener.local_addr()?;
        let live = Arc::new(Live { mail: RwLock::new(set.mail.clone()), code: CodeBook::default(), set });
        let taking = std::thread::spawn(move || {
            for caller in listener.incoming().flatten() {
                let live = Arc::clone(&live);
                std::thread::spawn(move || answer(&live, caller));
            }
        });
        Ok(Door { at, taking })
    }

    /// Wait as long as it listens.
    pub fn wait(self) {
        _ = self.taking.join();
    }
}

/// What a caller asked.
struct Ask {
    route: String,
    /// What follows `?` in the path.
    query: String,
    key: String,
    body: Vec<u8>,
}

/// Why a caller is refused: the status, the name of its words, and what
/// fills them.
struct No(u16, &'static str, String);

impl From<Refused> for No {
    fn from(refused: Refused) -> No {
        No(refused.status, refused.name, refused.why)
    }
}

/// Read one request and answer it.
fn answer(live: &Live, mut caller: TcpStream) {
    _ = caller.set_read_timeout(Some(Duration::from_secs(30)));
    let set = &live.set;
    let (status, body) = match read(&mut caller, set.serve.most).and_then(|ask| route(live, &ask)) {
        Ok(said) => (200, said),
        Err(No(status, name, why)) => (status, json!({ "error": set.say(&format!("code.{name}"), &[]), "message": set.say(&format!("say.{name}"), &[("why", &why)]) })),
    };
    let body = body.to_string();
    let head = format!("HTTP/1.1 {status} {}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", set.say(&status.to_string(), &[]), body.len());
    _ = caller.write_all(head.as_bytes()).and_then(|()| caller.write_all(body.as_bytes()));
}

/// The route asked for, done, when the caller sent its word.
fn route(live: &Live, ask: &Ask) -> Result<Value, No> {
    let set = &live.set;
    let action = set.route.get(&ask.route);
    let word = match set.change.list().iter().any(|(name, value)| name == "route" && value == action) {
        true => &set.admin,
        false => &set.serve.key,
    };
    if word.is_empty() || !same(ask.key.as_bytes(), word.as_bytes()) {
        return Err(No(401, "key", String::new()));
    }
    match action {
        "mail" => mail(live, &ask.body),
        "health" => Ok(json!({ "ok": true })),
        "see.mail" => Ok(change::see(&*live.mail.read().map_err(|_| No(409, "keep", String::new()))?)),
        "set.mail" => {
            let now = live.mail.read().map_err(|_| No(409, "keep", String::new()))?.clone();
            let new = change::take(set, &now, &ask.body)?;
            eprintln!("{}", set.say("log.change", &[("host", &new.host), ("port", &new.port.to_string())]));
            let seen = change::see(&new);
            *live.mail.write().map_err(|_| No(409, "keep", String::new()))? = new;
            Ok(seen)
        }
        "crash" => {
            let report = crash::take(set, &ask.body, Utc::now())?;
            let word = |name: &str| report.get(name).and_then(Value::as_str).unwrap_or_default().to_string();
            eprintln!("{}", set.say("log.crash", &[("app", &word("app")), ("version", &word("version")), ("system", &word("system"))]));
            Ok(json!({ "ok": true }))
        }
        "see.crash" => Ok(crash::see(set, &ask.query, Utc::now())?),
        "code" => {
            let now = live.mail.read().map_err(|_| No(502, "mail", String::new()))?.clone();
            Ok(code::ask(set, &now, &live.code, &ask.body, Instant::now())?)
        }
        "code.take" => Ok(code::take(&live.code, &ask.body, Instant::now())?),
        _ => Err(No(404, "route", String::new())),
    }
}

/// Send the letter in `body` through the mail server as it is now. It
/// comes from the mailbox: a `from` naming another address is not
/// believed, as the server would refuse it.
fn mail(live: &Live, body: &[u8]) -> Result<Value, No> {
    let set = &live.set;
    let now = live.mail.read().map_err(|_| No(502, "mail", String::new()))?.clone();
    let asked: Value = serde_json::from_slice(body).map_err(|_| No(400, "letter", String::new()))?;
    let word = |name: &str| asked.get(name).and_then(Value::as_str).unwrap_or_default();
    let from = match address(word("from")).eq_ignore_ascii_case(address(&now.from)) {
        true => word("from"),
        false => now.from.as_str(),
    };
    // A letter Phiora names goes in its look, its subject and words from the same rows; any other as it was handed.
    let letter = match dressed(&asked) {
        Some(look) => Letter::new(from, word("to"), &look.subject, &look.words).map(|letter| letter.with_html(Some(look.html))),
        None => Letter::new(from, word("to"), word("subject"), word("text")),
    }
    .ok_or(No(400, "letter", String::new()))?;
    let id = letter::id();
    match smtp::send(&now, &letter, &id) {
        Ok(()) => {
            eprintln!("{}", set.say("log.sent", &[("place", letter.place())]));
            Ok(json!({ "ok": true, "id": id }))
        }
        Err(fault) => {
            let why = fault.to_string();
            eprintln!("{}", set.say("log.failed", &[("place", letter.place()), ("why", &why)]));
            Err(No(502, "mail", why))
        }
    }
}

/// The letter Phiora names (`look`, a letter of data/letter/word.tsv): its subject, words and look, filled from its `values` (words and
/// numbers only) and sent from the app it names (Phiogy when it names none); nothing when it names no letter.
fn dressed(asked: &Value) -> Option<look::Dressed> {
    let kind = asked.get("look").and_then(Value::as_str)?;
    let values: Vec<(String, String)> = asked
        .get("values")
        .and_then(Value::as_object)
        .map(|all| {
            all.iter()
                .filter_map(|(name, value)| match value {
                    Value::String(text) => Some((name.clone(), text.clone())),
                    Value::Number(number) => Some((name.clone(), number.to_string())),
                    _ => None,
                })
                .collect()
        })
        .unwrap_or_default();
    let app = values.iter().find(|(name, _)| name == "app").map_or("Phiogy", |(_, app)| app.as_str());
    let own: Vec<(&str, &str)> = values.iter().map(|(name, value)| (name.as_str(), value.as_str())).collect();
    look::letter(kind, app, &own)
}

/// Read a request: its first line, the word it carries and its body.
fn read(caller: &mut TcpStream, most: usize) -> Result<Ask, No> {
    let bad = || No(400, "letter", String::new());
    let big = || No(413, "big", String::new());
    let mut held = Vec::new();
    let mut chunk = [0u8; 4096];
    let end = loop {
        if let Some(end) = held.windows(4).position(|four| four == b"\r\n\r\n") {
            break end;
        }
        match caller.read(&mut chunk) {
            Ok(0) | Err(_) => return Err(bad()),
            Ok(_) if held.len() > HEAD => return Err(big()),
            Ok(read) => held.extend_from_slice(&chunk[..read]),
        }
    };
    let head = String::from_utf8_lossy(&held[..end]).into_owned();
    let mut line = head.split("\r\n");
    let first: Vec<&str> = line.next().unwrap_or_default().split(' ').collect();
    let (path, query) = first.get(1).unwrap_or(&"").split_once('?').unwrap_or((first.get(1).unwrap_or(&""), ""));
    let route = format!("{} {path}", first.first().unwrap_or(&""));
    let header = |name: &str| line.clone().find_map(|row| row.split_once(':').filter(|(known, _)| known.trim().eq_ignore_ascii_case(name)).map(|(_, value)| value.trim().to_string()));
    let length: usize = header("content-length").and_then(|length| length.parse().ok()).unwrap_or(0);
    let key = header("authorization").and_then(|value| value.strip_prefix("Bearer ").map(str::to_string)).unwrap_or_default();
    if length > most {
        return Err(big());
    }
    let mut body = held[end + 4..].to_vec();
    while body.len() < length {
        match caller.read(&mut chunk) {
            Ok(0) | Err(_) => return Err(bad()),
            Ok(read) => body.extend_from_slice(&chunk[..read]),
        }
    }
    body.truncate(length);
    Ok(Ask { route, query: query.to_string(), key, body })
}
