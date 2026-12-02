//! A letter as a mail server takes it: who from, to whom, its subject and
//! its words, written out as RFC 5322 text. The words travel in base64,
//! so no line is too long, none starts with a dot, and nothing outside
//! ASCII is lost; a name or subject outside ASCII is an encoded word.

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use chrono::{DateTime, Utc};

/// A letter.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Letter {
    from: String,
    to: String,
    subject: String,
    text: String,
    /// The same letter as it looks (`look`), sent beside the words.
    html: Option<String>,
}

impl Letter {
    /// A letter, or nothing when `from` or `to` is not one plain address,
    /// or the subject or words are empty. Nothing that could end a line
    /// stays in the subject, so it cannot add a header.
    pub fn new(from: &str, to: &str, subject: &str, text: &str) -> Option<Letter> {
        let subject: String = subject.chars().map(|c| if c.is_control() { ' ' } else { c }).collect();
        let whole = plain(address(from)) && plain(to.trim()) && !subject.trim().is_empty() && !text.trim().is_empty();
        whole.then(|| Letter { from: from.trim().to_string(), to: to.trim().to_string(), subject: subject.trim().to_string(), text: text.to_string(), html: None })
    }

    /// The letter with its look beside its words: a reader that shows HTML shows the look, any other the words.
    pub fn with_html(self, html: Option<String>) -> Letter {
        Letter { html, ..self }
    }

    /// The address it comes from.
    pub fn sender(&self) -> &str {
        address(&self.from)
    }

    /// The address it goes to.
    pub fn to(&self) -> &str {
        &self.to
    }

    /// Where it goes: the part of the address after the `@`.
    pub fn place(&self) -> &str {
        self.to.rsplit_once('@').map_or("", |(_, place)| place)
    }

    /// The letter as the server takes it, written `at` and known by `id`.
    pub fn write(&self, at: DateTime<Utc>, id: &str) -> String {
        let domain = self.sender().rsplit_once('@').map_or("localhost", |(_, domain)| domain);
        let head = [
            ("From", named(&self.from)),
            ("To", self.to.clone()),
            ("Subject", word(&self.subject)),
            ("Date", at.to_rfc2822()),
            ("Message-ID", format!("<{id}@{domain}>")),
            ("MIME-Version", "1.0".to_string()),
        ];
        let mut out: String = head.iter().map(|(name, value)| format!("{name}: {value}\r\n")).collect();
        let words = ("text/plain; charset=utf-8", self.text.as_str());
        match &self.html {
            None => out.push_str(&part(words)),
            Some(html) => {
                // Two parts, the words first and the look last, as a reader takes the last it can show.
                let mark = format!("phione-{id}");
                out.push_str(&format!("Content-Type: multipart/alternative; boundary=\"{mark}\"\r\n\r\n"));
                for one in [words, ("text/html; charset=utf-8", html.as_str())] {
                    out.push_str(&format!("--{mark}\r\n{}", part(one)));
                }
                out.push_str(&format!("--{mark}--\r\n"));
            }
        }
        out
    }
}

/// One part of a letter: its type, then its words in base64, in lines short enough for any mail server.
fn part((kind, words): (&str, &str)) -> String {
    let mut out = format!("Content-Type: {kind}\r\nContent-Transfer-Encoding: base64\r\n\r\n");
    let body = STANDARD.encode(words.replace("\r\n", "\n").replace('\n', "\r\n"));
    body.as_bytes().chunks(76).for_each(|line| {
        out.push_str(&String::from_utf8_lossy(line));
        out.push_str("\r\n");
    });
    out
}

/// A new letter's id: the moment it was written, in nanoseconds.
pub fn id() -> String {
    let now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap_or_default();
    format!("{:x}", now.as_nanos())
}

/// The address in `Name <address>`, or the whole when there is no `<`.
pub fn address(named: &str) -> &str {
    match (named.rfind('<'), named.rfind('>')) {
        (Some(open), Some(close)) if open < close => named[open + 1..close].trim(),
        _ => named.trim(),
    }
}

/// Whether `text` is one plain address: someone, one `@`, a domain with a
/// dot, and nothing that could end a line, a header or a list.
pub fn plain(text: &str) -> bool {
    let bad = |c: char| c.is_whitespace() || c.is_control() || matches!(c, '<' | '>' | ',' | ';' | '"' | '(' | ')' | '\\' | '[' | ']');
    match text.split_once('@') {
        Some((who, place)) => {
            !who.is_empty() && place.contains('.') && !place.starts_with('.') && !place.ends_with('.') && !place.contains('@') && text.len() <= 254 && !text.chars().any(bad)
        }
        None => false,
    }
}

/// `Name <address>` with the name written so any header takes it.
fn named(from: &str) -> String {
    let name = from.rfind('<').map_or("", |open| from[..open].trim().trim_matches('"'));
    match name.is_empty() {
        true => format!("<{}>", address(from)),
        false => format!("{} <{}>", word(name), address(from)),
    }
}

/// A header's words: as they are when they are plain ASCII, an encoded
/// word otherwise.
fn word(text: &str) -> String {
    match text.chars().all(|c| c.is_ascii_alphanumeric() || " .-_!?:'".contains(c)) {
        true => text.to_string(),
        false => format!("=?UTF-8?B?{}?=", STANDARD.encode(text)),
    }
}
