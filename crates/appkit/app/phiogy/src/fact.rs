//! What is true of the person using Phiogy now, as the profile shows it
//! under their name: the look they chose and which Phiogy this is. A
//! window started with `--dev` says, besides, what only a developer
//! reads (the user, 6 December 2026: nothing technical where a person
//! looks): where the line is or why it is not, its limits, how many
//! rooms have a page on it and how many people are in calls, how many
//! hosts the site has and where they were read from, where choices are
//! kept, what carries the call this window is in, and why the last call
//! was refused. It is asked once a frame.
//!
//! What each row is called is `data/text.tsv`'s: `fact.<name>`.

use appkit::pui::state::{ON, PState};
use appkit::service::PTable;

use crate::board::lock;
use crate::part::Desk;
use crate::site::Site;

/// The shelf's path that says the window is a developer's (`--dev`).
pub const DEV: &str = "ui/dev";

/// Where a site was read from, as a person reads it: Phiora, the
/// app's own files, or the files because Phiora did not answer.
pub fn read(site: &Site, text: &PTable) -> String {
    match &site.asked {
        Some((at, true)) => text.fill("fact.phiora", "at", at),
        Some((at, false)) => text.fill("fact.unanswered", "at", at),
        None => text.get("fact.file").to_string(),
    }
}

impl Desk {
    /// Whether the window is a developer's, started with `--dev`.
    pub fn dev(&self) -> bool {
        self.shelf.get(DEV) == ON
    }
}

/// The line's limits, as the board has them.
fn limit(desk: &Desk) -> String {
    let text = &desk.text;
    let (caller, watch, beat) = {
        let board = lock(&desk.board);
        (board.limit.caller as u64, board.limit.watch as u64, board.limit.beat / 1000)
    };
    let said = [("fact.caller", caller), ("fact.watch", watch), ("fact.beat", beat)];
    let part: Vec<String> = said.iter().map(|(name, count)| text.fill(name, "count", &count.to_string())).collect();
    part.join(&format!(" {} ", text.get("between")))
}

/// The developer's rows: only in a window started with `--dev`.
fn dev(desk: &Desk) -> Vec<(&'static str, String)> {
    let text = &desk.text;
    let open = lock(&desk.board).open();
    let (room, call) = (open.len(), open.iter().map(|(_, call, _)| call).sum::<usize>());
    let count = |count: usize| text.fill("fact.count", "count", &count.to_string());
    let line = match desk.line.as_ref() {
        Ok(at) => at.clone(),
        Err(why) => text.fill("fact.closed", "why", why),
    };
    let place = desk.choice.place().unwrap_or_else(|| text.get("fact.nowhere").to_string());
    let engine = desk.calling().map(|seen| seen.engine).unwrap_or_default();
    vec![
        ("fact.line", line),
        ("fact.limit", limit(desk)),
        ("fact.room", count(room)),
        ("fact.call", count(call)),
        ("fact.venue", count(desk.site.venue.len())),
        ("fact.site", read(&desk.site, text)),
        ("fact.keep", place),
        ("fact.engine", engine),
        ("fact.refused", desk.refused.borrow().clone()),
    ]
}

/// The rows, a name and what it stands for.
pub fn fact(desk: &Desk) -> PTable {
    let text = &desk.text;
    let person = [("fact.look", text.get(&format!("look.{}", desk.shade.name())).to_string())];
    let more = match desk.dev() {
        true => dev(desk),
        false => Vec::new(),
    };
    let version = [("fact.version", env!("CARGO_PKG_VERSION").to_string())];
    let row = person.into_iter().chain(more).chain(version);
    let mut line: String = row.filter(|(_, value)| !value.is_empty()).map(|(name, value)| format!("{}\t{value}\n", text.get(name))).collect();
    // Who is signed in, for the profile's head: never the table's Guest when somebody is.
    let (kept, me) = (&desk.kept, desk.kept.me());
    let said = |name: &str| me[kept.word(name)].as_str().unwrap_or_default().to_string();
    let (name, mail) = match kept.guest() {
        true => (text.get("account.guest").to_string(), text.get("account.nobody").to_string()),
        false => (said("me.name"), format!("@{}", said("me.handle"))),
    };
    line.push_str(&format!("name\t{name}\nmail\t{mail}\n"));
    PTable::read(&line)
}
