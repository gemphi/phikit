//! Every screen of an app, as data (the user, 6 December 2026: "you could
//! rewrite the whole screens of the app with clicks in 5 minutes ... but
//! if you hard-code each screen then you're screwed"). One line of the
//! table is one part:
//!
//! * `screen`: the screen it belongs to; `<screen>@<mode>` is that
//!   screen's version for a layout mode, `row:<kind>` the row a list
//!   draws once for each record of that kind.
//! * `row`: the row it sits in; rows stand in the order they first
//!   appear. A row whose name begins `foot` is at the foot, one whose
//!   name begins `card` is a card of its own.
//! * `place`: `start`, `middle` or `end`, a row's three places.
//! * `part`: what is drawn (`part.rs`), or `list:<kind>`.
//! * `value`: its words; `{name}`, `{note}` and `{go}` are a record's.
//! * `go`: where a press goes: a screen, `back`, `mode:<name>` or
//!   `surface:<name>`; `-` for nowhere.
//!
//! A record is a line of the second table: its kind, its name, a note,
//! and where a press on it goes. A flow is a kind whose records are its
//! steps, in order; a screen is in the flow its `step` part names.

use crate::pui::core::PMode;

/// A row's three places.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum PThird {
    Start,
    #[default]
    Middle,
    End,
}

impl PThird {
    pub const ALL: [PThird; 3] = [PThird::Start, PThird::Middle, PThird::End];

    /// The place a table names: `start`, `end`, and the middle otherwise.
    pub fn named(word: &str) -> PThird {
        match word {
            "start" => PThird::Start,
            "end" => PThird::End,
            _ => PThird::Middle,
        }
    }
}

/// The word a table writes for nothing: no words, nowhere to go.
pub const NONE: &str = "-";
/// How the name of a list's part, of a record's row and of a screen's
/// version for a mode are written.
pub const LIST: &str = "list:";
pub const EACH: &str = "row:";
/// How the part that shows a kind's records as the main places, one row
/// of them at the foot, is written.
pub const NAV: &str = "nav:";
/// How the part that shows a kind's records as a row of story rings is
/// written.
pub const RINGS: &str = "rings:";
pub const FOR: char = '@';
/// The rows that are at the foot, the cards, and the top row.
pub const FOOT: &str = "foot";
pub const CARD: &str = "card";
pub const TOP: &str = "top";
/// The parts the table itself reads: what grows, what names a flow, and
/// what makes a screen a cover (the box shut).
pub const SPACE: &str = "space";
pub const STEP: &str = "step";
pub const LOGO: &str = "logo";

/// One part of a screen: a line of the table.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct PLine {
    pub screen: String,
    pub row: String,
    pub place: PThird,
    pub part: String,
    pub value: String,
    pub go: String,
}

/// One record of a kind: its name, a note, where a press on it goes, and
/// any more of its fields, each by its name (`likes=128`).
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct PRecord {
    pub kind: String,
    pub name: String,
    pub note: String,
    pub go: String,
    pub more: Vec<(String, String)>,
}

impl PRecord {
    pub fn new(kind: &str, name: &str, note: &str, go: &str) -> PRecord {
        PRecord { kind: kind.to_string(), name: name.to_string(), note: note.to_string(), go: go.to_string(), more: Vec::new() }
    }

    /// The same record with one more field.
    pub fn with(mut self, key: &str, value: &str) -> PRecord {
        self.more.push((key.to_string(), value.to_string()));
        self
    }

    /// A field of the record by its name; nothing for one it has not.
    pub fn field(&self, key: &str) -> Option<&str> {
        match key {
            "kind" => Some(self.kind.as_str()),
            "name" => Some(self.name.as_str()),
            "note" => Some(self.note.as_str()),
            "go" => Some(self.go.as_str()),
            other => self.more.iter().find(|(known, _)| known == other).map(|(_, value)| value.as_str()),
        }
    }

    /// A text with this record's own words in place of each `{field}`:
    /// nothing in place of a field it has not.
    pub fn fill(&self, text: &str) -> String {
        let mut out = String::new();
        let mut rest = text;
        while let Some((before, after)) = rest.split_once('{') {
            out.push_str(before);
            match after.split_once('}') {
                Some((key, tail)) => {
                    out.push_str(self.field(key).unwrap_or_default());
                    rest = tail;
                }
                None => {
                    out.push('{');
                    rest = after;
                }
            }
        }
        out + rest
    }
}

/// The rows of a table that say something: no empty line, no comment.
fn said(table: &str) -> impl Iterator<Item = Vec<&str>> {
    table.lines().filter(|line| !line.trim().is_empty() && !line.starts_with('#')).map(|line| line.split('\t').collect())
}

/// Every screen and every record.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct PScreens {
    line: Vec<PLine>,
    record: Vec<PRecord>,
}

impl PScreens {
    /// The screens of one table and the records of another.
    pub fn read(screen: &str, record: &str) -> PScreens {
        let cell = |row: &[&str], at: usize| row.get(at).copied().unwrap_or(NONE).to_string();
        let line = said(screen).map(|row| PLine { screen: cell(&row, 0), row: cell(&row, 1), place: PThird::named(row.get(2).copied().unwrap_or_default()), part: cell(&row, 3), value: cell(&row, 4), go: cell(&row, 5) });
        let more = |row: &[&str]| row.iter().skip(4).filter_map(|cell| cell.split_once('=')).map(|(key, value)| (key.to_string(), value.to_string())).collect();
        let record = said(record).map(|row| PRecord { kind: cell(&row, 0), name: cell(&row, 1), note: cell(&row, 2), go: cell(&row, 3), more: more(&row) });
        PScreens { line: line.collect(), record: record.collect() }
    }

    /// Whether there is a screen of that name.
    pub fn has(&self, screen: &str) -> bool {
        self.line.iter().any(|line| line.screen == screen)
    }

    /// The screen as a mode shows it: its version for that mode where it
    /// has one, else the one version.
    pub fn version(&self, screen: &str, mode: PMode) -> String {
        let own = format!("{screen}{FOR}{}", mode.name());
        match self.has(&own) {
            true => own,
            false => screen.to_string(),
        }
    }

    /// The parts of a screen, as the table lists them.
    pub fn part<'a>(&'a self, screen: &str) -> impl Iterator<Item = &'a PLine> + use<'a> {
        let screen = screen.to_string();
        self.line.iter().filter(move |line| line.screen == screen)
    }

    /// The rows of a screen, in the order they first appear, each with
    /// its parts.
    pub fn row(&self, screen: &str) -> Vec<(&str, Vec<&PLine>)> {
        let mut out: Vec<(&str, Vec<&PLine>)> = Vec::new();
        for line in self.part(screen) {
            match out.iter_mut().find(|(name, _)| *name == line.row) {
                Some((_, list)) => list.push(line),
                None => out.push((line.row.as_str(), vec![line])),
            }
        }
        out
    }

    /// The flow a screen is a step of: what its `step` part names.
    pub fn flow(&self, screen: &str) -> Option<&str> {
        self.part(screen).find(|line| line.part == STEP).map(|line| line.value.as_str())
    }

    /// Whether a screen is a cover: the brand is on it.
    pub fn cover(&self, screen: &str) -> bool {
        self.part(screen).any(|line| line.part == LOGO)
    }

    /// The records of a kind, in order: a flow's are its steps.
    pub fn of<'a>(&'a self, kind: &str) -> impl Iterator<Item = &'a PRecord> + use<'a> {
        let kind = kind.to_string();
        self.record.iter().filter(move |record| record.kind == kind)
    }

    /// The kinds whose records name one of that kind in a field called
    /// as the kind is (a character's `colour`), each once.
    pub fn owner(&self, kind: &str) -> Vec<&str> {
        let mut out: Vec<&str> = Vec::new();
        let named = self.record.iter().filter(|record| record.kind != kind && record.more.iter().any(|(key, _)| key == kind));
        named.for_each(|record| if !out.contains(&record.kind.as_str()) { out.push(record.kind.as_str()) });
        out
    }

    /// Which step of its flow a screen is, the first being nothing, and
    /// how many steps the flow has.
    pub fn at(&self, flow: &str, screen: &str) -> (Option<usize>, usize) {
        let own = screen.split(FOR).next().unwrap_or(screen);
        (self.of(flow).position(|step| step.go == own), self.of(flow).count())
    }

    /// Every screen that is one of its own: no record's row, no version.
    pub fn name(&self) -> Vec<&str> {
        let mut out: Vec<&str> = Vec::new();
        let own = self.line.iter().map(|line| line.screen.as_str()).filter(|name| !name.starts_with(EACH) && !name.contains(FOR));
        own.for_each(|name| if !out.contains(&name) { out.push(name) });
        out
    }
}
