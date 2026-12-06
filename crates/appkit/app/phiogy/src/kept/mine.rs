//! The person's own files: everything they shared in a room they can
//! still see, newest first, as Phiora lists it for them alone - Phiogy
//! as the drive of its artists (the user, 6 December 2026: "if it is
//! shared, my files, I should be able to see them ... phiogy is like the
//! drive of the artists"). The web's page reads the same list
//! (puikit's `screen-source.tsv`, Phiora's `/media/mine`).
//!
//! Asked for once, off the window's thread, and again when it is looked
//! at afresh (`mine_again`). What is asked, and every name in what
//! Phiora says, is `data/share.tsv`.

use appkit::service::PTable;
use serde_json::Value;

use super::Kept;
use super::media::Then;
use crate::data;

/// One file the person shared: its id in its room, the room as the line
/// names it, its kind and its name, how large it is, where it was
/// shared in words, and what Phiora opens it by.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Mine {
    pub id: String,
    pub room: String,
    pub kind: String,
    pub name: String,
    pub size: u64,
    pub place: String,
    pub open: String,
}

/// How large a file is, in words: whole bytes, else one place after the
/// point in the largest unit it fills (`size.unit`, the smallest first).
pub fn large(size: u64, unit: &str) -> String {
    let unit: Vec<&str> = unit.split_whitespace().collect();
    let (mut at, mut left) = (0, size as f64);
    while left >= 1024.0 && at + 1 < unit.len() {
        (at, left) = (at + 1, left / 1024.0);
    }
    let named = unit.get(at).copied().unwrap_or_default();
    match at {
        0 => format!("{size} {named}"),
        _ => format!("{left:.1} {named}"),
    }
}

impl Kept {
    /// The person's own files, as they came; none until they did, none
    /// for a guest and none where Phiora does not answer.
    pub fn mine(&self) -> Vec<Mine> {
        let word = PTable::read(data::SHARE);
        let said = |row: &Value, name: &str| row[word.get(name)].as_str().unwrap_or_default().to_string();
        let one = |row: &Value| Mine {
            id: said(row, "answer.id"),
            room: format!("{}/{}", said(row, "mine.app"), said(row, "mine.room")),
            kind: said(row, "answer.kind"),
            name: said(row, "answer.name"),
            size: row[word.get("answer.size")].as_u64().unwrap_or_default(),
            place: said(row, "mine.where"),
            open: said(row, "mine.open"),
        };
        self.media.mine.rows(self, word.get("mine"), word.get("mine.rows")).iter().map(one).collect()
    }

    /// Ask for them again the next time they are looked at.
    pub fn mine_again(&self) {
        self.media.mine.again();
    }

    /// Open one of the person's files in the system's own program, by
    /// what Phiora opens it by: at once where it was read, else once it
    /// is. `false` for one that is not theirs.
    pub fn open_mine(&self, open: &str) -> bool {
        let one = self.mine().into_iter().find(|one| one.open == open);
        one.is_some_and(|one| {
            self.take(&one.room, &one.id, &one.name, Then::Open);
            true
        })
    }
}
