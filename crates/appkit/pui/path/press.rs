//! What a press on a part of a screen does: a radio is picked, a part
//! that goes nowhere is the app's, `back` is the way back, a layout or a
//! surface is chosen, a link is the app's to open, and a screen is gone
//! to once the app lets the path leave.

use super::{BACK, LINK, MODE, PKind, PPath, PPiece, SURFACE};
use crate::pui::core::PPoint;
use crate::pui::window::PDeed;

impl PPath {
    /// A press on a part that is no field: the button sends what was
    /// typed on its way, so the keys are let go of (on a phone, the
    /// keyboard goes down and what the app says of it is seen).
    pub(super) fn pressed(&mut self, piece: &PPiece) -> bool {
        if piece.kind == PKind::Button {
            self.aim = None;
        }
        self.press(piece)
    }

    /// A press on a part: a radio is picked; a part that goes nowhere is
    /// the app's; `back` is the way back; a layout or a surface is
    /// chosen; a screen is gone to, once the app lets the path leave.
    pub(super) fn press(&mut self, piece: &PPiece) -> bool {
        let typed = |row: &str| self.typed(row);
        let chosen = piece.go.split_once(':').filter(|(what, _)| [MODE, SURFACE].contains(what));
        match (piece.kind, piece.go.as_str(), chosen) {
            (PKind::Radio, ..) => {
                piece.key.split_once('/').into_iter().for_each(|(kind, name)| self.guide.pick(kind, name));
                true
            }
            (_, "", _) => self.guide.act(&self.screen, &piece.key, &typed),
            (_, BACK, _) => {
                self.wish.borrow_mut().push(PDeed::Back);
                true
            }
            (_, link, _) if link.starts_with(LINK) => self.guide.link(&link[LINK.len()..]),
            (.., Some((what, value))) => {
                self.guide.choose(what, value);
                true
            }
            (_, to, None) => {
                if self.table.has(to) && self.guide.leave(&self.screen, to, &piece.key, &typed) {
                    // One of the main places is a place to begin from,
                    // not a step further: the pages before it go.
                    let before = Some(PDeed::Jump(0)).filter(|_| piece.kind == PKind::Nav);
                    self.wish.borrow_mut().extend(before.into_iter().chain([PPath::step(&self.page, to)]));
                }
                true
            }
        }
    }

    /// The part a press at that place of the window is on: the smallest,
    /// of those that take one.
    pub(super) fn under(&self, place: PPoint) -> Option<PPiece> {
        let taken = |piece: &&PPiece| piece.rect.contains(place) && (!piece.go.is_empty() || matches!(piece.kind, PKind::Field | PKind::Radio | PKind::Button | PKind::Quiet | PKind::Small));
        let area = |piece: &&PPiece| piece.rect.size.width * piece.rect.size.height;
        self.laid.borrow().piece.iter().filter(taken).min_by(|one, other| area(one).total_cmp(&area(other))).cloned()
    }
}
