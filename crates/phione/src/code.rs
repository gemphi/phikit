//! Signing in by a code mailed. Phiora asks for a code for an address;
//! Phione makes one from the system's randomness, keeps it in memory
//! only, and mails it from the house mailbox. Phiora hands back what the
//! person typed, and Phione says whether it is the one: it works once,
//! for `life` seconds, and a few wrong tries end it. An address waits a
//! while between codes and is sent only so many an hour. Everything is
//! `data/code.tsv`.

use std::collections::{HashMap, VecDeque};
use std::sync::{Mutex, MutexGuard};
use std::time::{Duration, Instant};

use ring::rand::{SecureRandom, SystemRandom};
use serde_json::{Value, json};

use crate::letter::{self, Letter, address, plain};
use crate::look;
use crate::refused::{Refused, refused};
use crate::secret::same;
use crate::set::{Mail, Set};
use crate::smtp;

/// The codes out now, by the address they went to.
#[derive(Default)]
pub struct CodeBook(Mutex<HashMap<String, Held>>);

/// One address's code, and when it was sent codes.
#[derive(Default)]
struct Held {
    code: String,
    until: Option<Instant>,
    tries: u32,
    sent: VecDeque<Instant>,
}

const HOUR: Duration = Duration::from_secs(3600);

impl CodeBook {
    fn open(&self) -> MutexGuard<'_, HashMap<String, Held>> {
        self.0.lock().unwrap_or_else(std::sync::PoisonError::into_inner)
    }
}

fn number(set: &Set, name: &str) -> u64 {
    set.code.get(name).parse().unwrap_or(0)
}

/// Make a code for the address in `body` and mail it through `mail`.
pub fn ask(set: &Set, mail: &Mail, book: &CodeBook, body: &[u8], now: Instant) -> Result<Value, Refused> {
    let asked: Value = serde_json::from_slice(body).map_err(|_| refused(400, "letter", ""))?;
    let to = asked.get("to").and_then(Value::as_str).unwrap_or_default().trim().to_string();
    if !plain(&to) || to != address(&to) {
        return Err(refused(400, "letter", ""));
    }
    let app = asked.get("app").and_then(Value::as_str).filter(|app| !app.is_empty() && app.chars().all(|c| c.is_alphanumeric() || c == ' ')).unwrap_or(set.code.get("app"));
    let code = make(number(set, "digits") as u32).ok_or_else(|| refused(502, "mail", "no randomness"))?;
    let life = Duration::from_secs(number(set, "life"));
    let minutes = (life.as_secs() / 60).to_string();
    let fill = [("app", app), ("code", code.as_str()), ("minutes", minutes.as_str())];
    let dressed = look::letter("code", app, &[fill[0], fill[1], fill[2], ("email", to.as_str())]).ok_or_else(|| refused(502, "letter", "no look"))?;
    let letter = Letter::new(&mail.from, &to, &dressed.subject, &dressed.words).ok_or_else(|| refused(400, "letter", ""))?.with_html(Some(dressed.html));
    let key = to.to_lowercase();
    {
        let mut book = book.open();
        book.retain(|_, held| held.until.is_some_and(|until| until > now) || held.sent.back().is_some_and(|sent| now.duration_since(*sent) < HOUR));
        let held = book.entry(key.clone()).or_default();
        held.sent.retain(|sent| now.duration_since(*sent) < HOUR);
        let wait = Duration::from_secs(number(set, "wait"));
        if let Some(left) = held.sent.back().map(|sent| now.duration_since(*sent)).filter(|since| *since < wait).map(|since| wait - since) {
            return Err(refused(429, "wait", &left.as_secs().max(1).to_string()));
        }
        if held.sent.len() as u64 >= number(set, "hour") {
            return Err(refused(429, "many", ""));
        }
        *held = Held { code: code.clone(), until: Some(now + life), tries: number(set, "tries") as u32, sent: std::mem::take(&mut held.sent) };
        held.sent.push_back(now);
    }
    // The letter goes with nothing held, so other addresses are not kept waiting on the mail server. A Phione that
    // shows its codes (one's own machine, no mailbox) keeps the code whether or not the letter went.
    let shown = (set.code.get("show") == "yes").then_some(code);
    match (smtp::send(mail, &letter, &letter::id()), &shown) {
        (Ok(()), _) => eprintln!("{}", set.say("log.code", &[("place", letter.place())])),
        (Err(fault), Some(_)) => eprintln!("{}", set.say("log.failed", &[("place", letter.place()), ("why", &fault.to_string())])),
        (Err(fault), None) => {
            if let Some(held) = book.open().get_mut(&key) {
                (held.code, held.until) = (String::new(), None);
                held.sent.pop_back();
            }
            return Err(refused(502, "mail", &fault.to_string()));
        }
    }
    Ok(json!({ "ok": true, "wait": number(set, "wait"), "life": life.as_secs(), "code": shown }))
}

/// Whether the code in `body` is the one mailed to its address. Right, it
/// is used up; wrong, a try is gone, and with the last the code.
pub fn take(book: &CodeBook, body: &[u8], now: Instant) -> Result<Value, Refused> {
    let asked: Value = serde_json::from_slice(body).map_err(|_| refused(400, "code", ""))?;
    let word = |name: &str| asked.get(name).and_then(Value::as_str).unwrap_or_default().trim().to_lowercase();
    let (key, typed) = (word("to"), word("code").replace(' ', ""));
    let mut book = book.open();
    let Some(held) = book.get_mut(&key).filter(|held| !held.code.is_empty() && held.until.is_some_and(|until| until > now)) else {
        return Err(refused(400, "code", ""));
    };
    if same(typed.as_bytes(), held.code.as_bytes()) {
        (held.code, held.until) = (String::new(), None);
        return Ok(json!({ "ok": true }));
    }
    held.tries = held.tries.saturating_sub(1);
    if held.tries == 0 {
        (held.code, held.until) = (String::new(), None);
    }
    Err(refused(400, "code", ""))
}

/// A code of `digits` digits, each as likely as any other.
fn make(digits: u32) -> Option<String> {
    let span = 10u64.checked_pow(digits.clamp(4, 12))?;
    let limit = u64::MAX - u64::MAX % span;
    let random = SystemRandom::new();
    loop {
        let mut byte = [0u8; 8];
        random.fill(&mut byte).ok()?;
        let drawn = u64::from_le_bytes(byte);
        if drawn < limit {
            return Some(format!("{:0width$}", drawn % span, width = digits.clamp(4, 12) as usize));
        }
    }
}
