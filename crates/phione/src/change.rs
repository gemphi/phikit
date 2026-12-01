//! The mail server changed while Phione runs, as the house moves from
//! one mail provider to another: an administrator sends the rows that
//! change; each must be one `data/change.tsv` allows, within its limits;
//! Phione signs in to the new server to try it; only then is the change
//! kept, in the server's own `mail.tsv`, with the file before it kept
//! beside it. A password is written there only when a change gives one.

use std::path::Path;

use phitable::PTable;
use serde_json::{Map, Value, json};

use crate::letter::{address, plain};
use crate::set::{Mail, Set};
use crate::smtp;

/// Why a change was not taken: the status, the name of its words, and
/// what fills them.
pub struct Refused {
    pub status: u16,
    pub name: &'static str,
    pub why: String,
}

fn refused(status: u16, name: &'static str, why: &str) -> Refused {
    Refused { status, name, why: why.to_string() }
}

/// The rows that are not secret, in the order a file has them.
const PLAIN: [&str; 6] = ["host", "port", "security", "from", "hello", "wait"];
/// The rows that are.
const SECRET: [&str; 2] = ["mailbox", "password"];

/// The mail server's settings as an administrator sees them: the
/// password only as set or not.
pub fn see(mail: &Mail) -> Value {
    json!({
        "host": mail.host, "port": mail.port, "security": mail.security.name(), "from": mail.from,
        "hello": mail.hello, "wait": mail.wait.as_secs(), "mailbox": mail.user, "password": !mail.pass.is_empty(),
    })
}

/// Take a change to `now`: the new mail server, once tried and kept.
pub fn take(set: &Set, now: &Mail, body: &[u8]) -> Result<Mail, Refused> {
    let folder = set.over.as_deref().ok_or_else(|| refused(409, "keep", ""))?;
    let asked: Map<String, Value> = serde_json::from_slice::<Value>(body).ok().and_then(|asked| asked.as_object().cloned()).ok_or_else(|| refused(400, "row", "{}"))?;
    let allowed = every(&set.change, "row");
    let mut row = rows(now);
    for (name, value) in &asked {
        let value = match value {
            Value::String(text) => text.trim().to_string(),
            Value::Number(number) => number.to_string(),
            _ => return Err(refused(400, "row", name)),
        };
        if !allowed.contains(&name.as_str()) || value.chars().any(char::is_control) {
            return Err(refused(400, "row", name));
        }
        row.iter_mut().filter(|(known, _)| known == name).for_each(|(_, was)| *was = value.clone());
    }
    let mail = Mail::read(&PTable::read(&text(&row, &|_| true)), &|_| None);
    within(set, &mail)?;
    smtp::check(&mail).map_err(|fault| refused(502, "try", &fault.to_string()))?;
    let before = std::fs::read_to_string(folder.join("mail.tsv")).unwrap_or_default();
    let kept = PTable::read(&before);
    let secret = |name: &str| asked.contains_key(name) || !kept.get(name).is_empty();
    keep(folder, &before, &text(&row, &secret)).map_err(|error| refused(409, "keep", &error.to_string()))?;
    Ok(mail)
}

/// Every value a table gives a name.
fn every<'a>(table: &'a PTable, name: &str) -> Vec<&'a str> {
    table.list().iter().filter(|(known, _)| known == name).map(|(_, value)| value.as_str()).collect()
}

/// The rows of a mail server, secrets too.
fn rows(mail: &Mail) -> Vec<(String, String)> {
    let value = [mail.host.clone(), mail.port.to_string(), mail.security.name().to_string(), mail.from.clone(), mail.hello.clone(), mail.wait.as_secs().to_string(), mail.user.clone(), mail.pass.clone()];
    PLAIN.iter().chain(&SECRET).map(|name| name.to_string()).zip(value).collect()
}

/// The rows as a table's text, the secrets only where `secret` says.
fn text(row: &[(String, String)], secret: &dyn Fn(&str) -> bool) -> String {
    row.iter().filter(|(name, _)| !SECRET.contains(&name.as_str()) || secret(name)).map(|(name, value)| format!("{name}\t{value}\n")).collect()
}

/// Whether the new server is within the limits of `data/change.tsv`.
fn within(set: &Set, mail: &Mail) -> Result<(), Refused> {
    let near = set.change.get("near") == "yes";
    let most: u64 = set.change.get("wait").parse().unwrap_or(60);
    let checks = [
        ("host", named(&mail.host, near)),
        ("hello", named(&mail.hello, near)),
        ("port", every(&set.change, "port").contains(&mail.port.to_string().as_str())),
        ("security", every(&set.change, "security").contains(&mail.security.name())),
        ("wait", (1..=most).contains(&mail.wait.as_secs())),
        ("from", plain(address(&mail.from))),
    ];
    match checks.iter().find(|(_, fine)| !fine) {
        Some((name, _)) => Err(refused(400, "row", name)),
        None => Ok(()),
    }
}

/// Whether `host` is a name a server may have: letters, digits, `-` and
/// `.`; and, unless `near`, one with a dot that is not this machine or a
/// bare address of numbers.
fn named(host: &str, near: bool) -> bool {
    let letters = !host.is_empty() && host.len() <= 253 && host.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '.');
    let far = host.contains('.') && !host.eq_ignore_ascii_case("localhost") && !host.chars().all(|c| c.is_ascii_digit() || c == '.') && !host.ends_with(".local") && !host.ends_with(".internal");
    letters && (near || far)
}

/// Write the new rows, the file before them kept beside them.
fn keep(folder: &Path, before: &str, rows: &str) -> std::io::Result<()> {
    let file = folder.join("mail.tsv");
    if !before.is_empty() {
        let stamp = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap_or_default().as_secs();
        std::fs::rename(&file, folder.join(format!("mail.tsv.{stamp}")))?;
    }
    std::fs::write(&file, rows)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&file, std::fs::Permissions::from_mode(0o600))?;
    }
    Ok(())
}
