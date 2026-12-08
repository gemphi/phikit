//! What a press on a part of a screen does: a radio or a tab is picked,
//! a cell of a collection is picked and can be taken back, an icon of a
//! bar opens its menu, a part that goes nowhere is the app's, `back` is
//! the way back, a layout or a surface is chosen, a link is the app's
//! to open, and a screen is gone to once the app lets the path leave.

use super::collection::{GRID, MENU, MORE, OF};
use super::gallery::{FIND, FOUND, LIKE, UNDO};
use super::lay::PGround;
use super::pick::{chosen, worn};
use super::table::{NONE, PThird};
use super::{BACK, LINK, MODE, PKind, PPath, PPiece, SURFACE};
use crate::pui::core::{PPoint, PRect};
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
        let named = piece.key.split_once('/');
        match (piece.kind, piece.go.as_str(), chosen) {
            // A radio and a tab are picked. A choice of a menu puts the
            // menu away, but for the hand's one menu, which stays up.
            (PKind::Radio | PKind::Tab, ..) => {
                named.into_iter().for_each(|(kind, name)| self.guide.pick(kind, name));
                let open = self.guide.picked(MENU).filter(|open| open != MORE);
                open.into_iter().for_each(|_| self.guide.pick(MENU, NONE));
                true
            }
            // An icon of a bar opens its menu, or puts it away; one of a
            // heading folds its group, or opens it.
            (PKind::Icon, ..) => {
                let turned = |kind: &str, what: &str| match self.guide.picked(kind).as_deref() == Some(what) {
                    true => NONE.to_string(),
                    false => what.to_string(),
                };
                named.into_iter().for_each(|(kind, what)| self.guide.pick(kind, &turned(kind, what)));
                true
            }
            // A cell is picked, in a way that can be taken back, and
            // then goes where its row says.
            (PKind::Cell, to, _) => {
                named.into_iter().for_each(|(kind, name)| self.guide.take(&self.screen, kind, name));
                self.leave(piece, to);
                true
            }
            (_, UNDO, _) => {
                self.guide.undo(&self.screen);
                true
            }
            (_, LIKE, _) => {
                self.like();
                true
            }
            // The search's icon shows its field, which has the keys,
            // or puts it away and what it found with it.
            (_, FIND, _) => {
                let shown = self.guide.picked(FIND).is_some();
                self.guide.pick(FIND, match shown {
                    true => NONE,
                    false => FIND,
                });
                self.guide.pick(FOUND, NONE);
                let key = self.key(FIND);
                self.field.borrow_mut().retain(|(known, _)| shown && *known != key || !shown);
                self.aim = Some(key).filter(|_| !shown);
                true
            }
            // What the app did with what was typed in that row is done:
            // the row's line is empty again (a message was sent).
            (_, "", _) => {
                let done = self.guide.act(&self.screen, &piece.key, &typed);
                let key = self.key(&piece.key);
                self.field.borrow_mut().retain(|(known, _)| !done || *known != key);
                done
            }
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
                self.leave(piece, to);
                true
            }
        }
    }

    /// Go to a screen from a part, once the app lets the path leave.
    fn leave(&self, piece: &PPiece, to: &str) {
        let typed = |row: &str| self.typed(row);
        if self.table.has(to) && self.guide.leave(&self.screen, to, &piece.key, &typed) {
            // One of the main places is a place to begin from, not a
            // step further: the pages before it go.
            // And it stands on the first of them, which is home: the
            // way back from any other is there, never off the path.
            let home = self.laid.borrow().piece.iter().find(|one| one.kind == PKind::Nav).map(|one| one.go.clone());
            let under = home.filter(|home| piece.kind == PKind::Nav && home != to && self.table.has(home)).map(|home| PPath::step(&self.page, &home));
            let before = Some(PDeed::Jump(0)).filter(|_| piece.kind == PKind::Nav);
            self.wish.borrow_mut().extend(before.into_iter().chain(under).chain([PPath::step(&self.page, to)]));
        }
    }

    /// What is worn of the kind the screen's collection shows is kept,
    /// or let go where it was kept.
    fn like(&self) {
        let (shown, guide) = (self.table.version(&self.screen, self.mode()), self.guide.as_ref());
        let named = self.table.part(&shown).find_map(|line| line.part.strip_prefix(GRID).map(str::to_string));
        let kind = named.and_then(|named| match named.strip_prefix('@') {
            Some(tab) => chosen(&self.table, guide, tab).and_then(|tab| tab.field(OF).map(str::to_string)),
            None => Some(named.clone()),
        });
        let now = kind.and_then(|kind| worn(&self.table, guide, &kind));
        now.into_iter().for_each(|now| self.guide.keep(&now.kind, &now.name));
    }

    /// The part a press at that place of the window is on: the smallest,
    /// of those that take one. What floats is over everything: a press
    /// is on it, or puts it away. What turns under a wheel takes a
    /// press only where it shows.
    pub(super) fn under(&self, place: PPoint) -> Option<PPiece> {
        let laid = self.laid.borrow();
        let takes = |piece: &&PPiece| !piece.go.is_empty() || matches!(piece.kind, PKind::Field | PKind::Radio | PKind::Button | PKind::Quiet | PKind::Small | PKind::Tab | PKind::Icon | PKind::Cell);
        let taken = |piece: &&PPiece| piece.rect.contains(place) && takes(piece);
        let area = |piece: &&PPiece| piece.rect.size.width * piece.rect.size.height;
        if !laid.over.is_empty() {
            let away = || PPiece { kind: PKind::Icon, rect: PRect::default(), line: Vec::new(), go: String::new(), key: format!("{MENU}/{}", self.guide.picked(MENU).unwrap_or_default()), side: PThird::Middle, on: false, faint: false, end: false };
            return laid.over.iter().filter(taken).min_by(|one, other| area(one).total_cmp(&area(other))).cloned().or_else(|| Some(away()));
        }
        let seen = |(at, _): &(usize, &PPiece)| *at < laid.fixed.1 || laid.clip.contains(place);
        let on = laid.piece.iter().enumerate().filter(seen).map(|(_, piece)| piece).filter(taken).min_by(|one, other| area(one).total_cmp(&area(other))).cloned();
        // A line of a list that goes to one place takes a press anywhere
        // on it, not only on the part that says so (its arrow, its
        // button): a finger lands on the name.
        on.or_else(|| {
            let shown = |(at, _): &(usize, &(PGround, PRect))| *at < laid.fixed.0 || laid.clip.contains(place);
            let line = laid.ground.iter().enumerate().filter(shown).map(|(_, ground)| ground).find(|(kind, rect)| matches!(kind, PGround::Item | PGround::Within) && rect.contains(place)).map(|(_, rect)| *rect)?;
            // Only what goes somewhere: a control that does something
            // to the line (drops it, adds a person) wants its own press.
            let mut going = laid.piece.iter().filter(|piece| line.contains(piece.rect.center()) && !piece.go.is_empty());
            let one = going.next().cloned();
            one.filter(|_| going.next().is_none())
        })
    }
}
