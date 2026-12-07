//! What is picked of each kind, and what a pick stands on until one is
//! made: one record a kind (a radio, a tab, a cell of a collection).
//! A pick made on a cell can be taken back (`undo`), and what stands
//! picked can be kept (`keep`: the heart) and found again later.
//!
//! An app keeps one `PPicks` and answers the path from it
//! (`PGuide::picked`, `pick`, `take`, `undo`, `trail`, `keep`, `kept`).

use std::cell::RefCell;

use super::guide::PGuide;
use super::lay::PLayer;
use super::table::{NONE, PRecord, PScreens};

/// A record's field for the label that marks it as the person's own:
/// the marked record of a kind is the one picked until another is.
pub const MARK: &str = "mark";

/// One pick as it was made: on which screen, of which kind, and what
/// stood picked of that kind before it.
type Taken = (String, String, Option<String>);

/// The picks a person has made, the ones that can be taken back, and
/// what they kept.
#[derive(Debug, Default)]
pub struct PPicks {
    now: RefCell<Vec<(String, String)>>,
    past: RefCell<Vec<Taken>>,
    kept: RefCell<Vec<(String, String)>>,
}

impl PPicks {
    /// The name picked of a kind; nothing while none was.
    pub fn picked(&self, kind: &str) -> Option<String> {
        self.now.borrow().iter().find(|(known, _)| known == kind).map(|(_, name)| name.clone())
    }

    /// That record of that kind is the one picked; the table's word for
    /// nothing (`-`) leaves none picked.
    pub fn pick(&self, kind: &str, name: &str) {
        let mut now = self.now.borrow_mut();
        now.retain(|(known, _)| known != kind);
        now.extend(Some((kind.to_string(), name.to_string())).filter(|_| name != NONE));
    }

    /// A pick that can be taken back: made on that screen.
    pub fn take(&self, screen: &str, kind: &str, name: &str) {
        self.past.borrow_mut().push((screen.to_string(), kind.to_string(), self.picked(kind)));
        self.pick(kind, name);
    }

    /// The last pick made on that screen is taken back: what stood
    /// picked before it stands again.
    pub fn undo(&self, screen: &str) {
        let last = self.past.borrow().iter().rposition(|(on, ..)| on == screen);
        let taken = last.map(|at| self.past.borrow_mut().remove(at));
        taken.into_iter().for_each(|(_, kind, before)| self.pick(&kind, before.as_deref().unwrap_or(NONE)));
    }

    /// The kinds picked from and what stands picked of each, the newest
    /// pick first, each kind once.
    pub fn trail(&self) -> Vec<(String, String)> {
        let mut out: Vec<(String, String)> = Vec::new();
        for (_, kind, _) in self.past.borrow().iter().rev() {
            let standing = self.picked(kind).filter(|_| !out.iter().any(|(known, _)| known == kind));
            out.extend(standing.map(|name| (kind.clone(), name)));
        }
        out
    }

    /// Keep that record, or let it go where it was kept: kept once.
    pub fn keep(&self, kind: &str, name: &str) {
        let mut kept = self.kept.borrow_mut();
        let was = kept.iter().any(|(known, named)| known == kind && named == name);
        kept.retain(|(known, named)| !(known == kind && named == name));
        kept.extend((!was).then(|| (kind.to_string(), name.to_string())));
    }

    /// Everything kept, in the order it was.
    pub fn kept(&self) -> Vec<(String, String)> {
        self.kept.borrow().clone()
    }
}

/// The records of a kind: the app's own where it has them.
pub fn record(table: &PScreens, guide: &dyn PGuide, kind: &str) -> Vec<PRecord> {
    guide.record(kind).unwrap_or_else(|| table.of(kind).cloned().collect())
}

/// The record of a kind that is worn: the one the person picked; until
/// they did, the kind's marked record (`mark`); else the one a record
/// of another kind names (a character's own colour, by her field
/// `colour`). Nothing where none of these is.
pub fn worn(table: &PScreens, guide: &dyn PGuide, kind: &str) -> Option<PRecord> {
    let all = record(table, guide, kind);
    let by = |name: &str| all.iter().find(|record| record.name == name).cloned();
    let marked = |all: &[PRecord]| all.iter().find(|record| record.field(MARK).is_some_and(|mark| !mark.is_empty())).cloned();
    let picked = guide.picked(kind).and_then(|name| by(&name));
    let named = || {
        table.owner(kind).into_iter().find_map(|owner| {
            let theirs = record(table, guide, owner);
            let one = guide.picked(owner).and_then(|name| theirs.iter().find(|record| record.name == name).cloned()).or_else(|| marked(&theirs)).or_else(|| theirs.first().cloned())?;
            by(one.field(kind)?)
        })
    };
    picked.or_else(|| marked(&all)).or_else(named)
}

/// The record of a kind that stands picked: the one worn, else the
/// kind's first (a radio's list always has one picked).
pub fn chosen(table: &PScreens, guide: &dyn PGuide, kind: &str) -> Option<PRecord> {
    worn(table, guide, kind).or_else(|| record(table, guide, kind).into_iter().next())
}

/// A text with the picked record's words in place of each
/// `{@kind.field}`: nothing in place of one there is none of.
pub fn held(table: &PScreens, guide: &dyn PGuide, text: &str) -> String {
    let (mut out, mut rest) = (String::new(), text);
    while let Some((before, after)) = rest.split_once("{@") {
        out.push_str(before);
        match after.split_once('}') {
            Some((key, tail)) => {
                let word = key.split_once('.').and_then(|(kind, field)| chosen(table, guide, kind)?.field(field).map(str::to_string));
                out.push_str(&word.unwrap_or_default());
                rest = tail;
            }
            None => {
                out.push_str("{@");
                rest = after;
            }
        }
    }
    out + rest
}

impl PLayer<'_> {
    /// The record of a kind that stands picked (`chosen`).
    pub(super) fn chosen(&self, kind: &str) -> Option<PRecord> {
        chosen(self.table, self.guide, kind)
    }

    /// The record of a kind that is worn (`worn`).
    pub(super) fn worn(&self, kind: &str) -> Option<PRecord> {
        worn(self.table, self.guide, kind)
    }

    /// A record's words with the picked records' in them (`held`).
    pub(super) fn held(&self, text: &str) -> String {
        held(self.table, self.guide, text)
    }

    /// A table's value with the picked records' words in it: one that
    /// is `@kind.field` and nothing else is that field, and inside
    /// other words `{@kind.field}` is.
    pub(super) fn own(&self, text: &str) -> String {
        let whole = text.strip_prefix('@').filter(|rest| rest.contains('.') && !rest.contains([' ', '{']));
        let field = whole.and_then(|rest| rest.split_once('.')).map(|(kind, field)| self.chosen(kind).and_then(|record| record.field(field).map(str::to_string)).unwrap_or_default());
        self.held(&field.unwrap_or_else(|| text.to_string()))
    }
}
