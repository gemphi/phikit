//! The path: an app's screens drawn from one table by one renderer, each
//! a full screen with a way back, never an overlay (the user, 6 December
//! 2026: "linked lists where there's always a back button because we
//! need to follow the path of the user"). It is one page of the window's
//! trail (`window/trail.rs`): a press that goes to a screen puts that
//! screen on the trail, `back` takes it off, and the stage slides them.
//!
//! The view knows parts, never screens: what a screen holds is the
//! table's (`path/table.rs`), how it stands the lunch box's
//! (`path/lay.rs`), and what only the app can say or do the guide's
//! (`path/guide.rs`).

mod column;
mod draw;
mod flow;
mod ground;
mod guide;
mod lay;
mod list;
mod part;
mod row;
mod table;

pub use guide::{PGuide, PPlain};
pub use lay::{PGround, PLaid, PLayer};
pub use part::{PKind, PPiece};
pub use table::{PLine, PThird, PRecord, PScreens};

use std::cell::{Cell, RefCell};
use std::rc::Rc;

use crate::pui::control::{PControl, PField};
use crate::pui::core::light::ground;
use crate::pui::core::{PDraw, PEvent, PMode, PPaint, PPoint, PRect, PSize, PView};
use crate::pui::window::{PDeed, PStep, PWish};

/// The words a table writes for the way back, and before a layout and a
/// surface a person chooses.
pub const BACK: &str = "back";
pub const MODE: &str = "mode";
pub const SURFACE: &str = "surface";

/// An app's screens, one shown at a time.
pub struct PPath {
    frame: PRect,
    table: Rc<PScreens>,
    guide: Rc<dyn PGuide>,
    wish: PWish,
    /// The page of the trail it is, and the screen it shows.
    page: String,
    screen: String,
    /// What was typed, by screen and row, and the field that has the keys.
    field: RefCell<Vec<(String, PField)>>,
    aim: Option<String>,
    /// The screen as it was drawn last, how much of it is scrolled past,
    /// and where it was drawn in the window.
    laid: RefCell<PLaid>,
    lift: Cell<f32>,
    origin: Cell<PPoint>,
    /// How high it was and which line had the keys when last drawn.
    seen: RefCell<(f32, Option<String>)>,
}

impl PPath {
    /// The path as the page `page` of the trail, on its first screen.
    pub fn new(page: &str, first: &str, table: Rc<PScreens>, guide: Rc<dyn PGuide>, wish: PWish) -> PPath {
        PPath { frame: PRect::default(), table, guide, wish, page: page.to_string(), screen: first.to_string(), field: RefCell::default(), aim: None, laid: RefCell::default(), lift: Cell::default(), origin: Cell::default(), seen: RefCell::default() }
    }

    /// The layout: the one the person chose, else what the width says.
    pub fn mode(&self) -> PMode {
        self.guide.mode().unwrap_or_else(|| PMode::of_width(self.frame.size.width))
    }

    /// The screen shown, by its own name.
    pub fn screen(&self) -> &str {
        &self.screen
    }

    /// What a field of the screen shown is kept under: the screen, then
    /// the field's row.
    fn key(&self, row: &str) -> String {
        format!("{}/{row}", self.screen)
    }

    /// What was typed into the field of that row of the screen shown.
    pub fn typed(&self, row: &str) -> String {
        let key = self.key(row);
        self.field.borrow().iter().find(|(known, _)| *known == key).map(|(_, field)| field.value()).unwrap_or_default()
    }

    /// The step of the trail a screen is.
    pub fn step(page: &str, screen: &str) -> PDeed {
        PDeed::Go(PStep::new(page, screen, screen))
    }

    /// A press on a part: a radio is picked; a part that goes nowhere is
    /// the app's; `back` is the way back; a layout or a surface is
    /// chosen; a screen is gone to, once the app lets the path leave.
    fn press(&mut self, piece: &PPiece) -> bool {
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
    fn under(&self, place: PPoint) -> Option<PPiece> {
        let taken = |piece: &&PPiece| piece.rect.contains(place) && (!piece.go.is_empty() || matches!(piece.kind, PKind::Field | PKind::Radio | PKind::Button | PKind::Quiet | PKind::Small));
        let area = |piece: &&PPiece| piece.rect.size.width * piece.rect.size.height;
        self.laid.borrow().piece.iter().filter(taken).min_by(|one, other| area(one).total_cmp(&area(other))).cloned()
    }
}

/// The field kept under that name, made the first time it is asked for:
/// one that stands in a box something else drew.
fn kept<'a>(field: &'a mut Vec<(String, PField)>, key: &str) -> &'a mut PField {
    let at = field.iter().position(|(known, _)| known == key).unwrap_or_else(|| {
        let mut new = PField::new(PRect::default());
        new.bare = true;
        field.push((key.to_string(), new));
        field.len() - 1
    });
    &mut field[at].1
}

impl PDraw for PPath {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let whole = PRect { origin, size: self.frame.size };
        self.origin.set(origin);
        // The screen stands on the window's own ground, all of it.
        ground(paint, whole);
        let shown = self.table.version(&self.screen, self.mode());
        let layer = PLayer { paint: &*paint, table: &self.table, guide: self.guide.as_ref(), screen: &shown, mode: self.mode() };
        // Where its room changed (a phone's keyboard came up) or the keys
        // went to another line, the line that has them is turned into
        // sight (`column.rs`); after that a person scrolls as they like.
        let now = (whole.size.height, self.aim.clone());
        let keyed = |piece: &PPiece| piece.kind == PKind::Field && self.aim.as_deref() == Some(self.key(&piece.key).as_str());
        let (laid, lift) = match self.seen.replace(now.clone()) != now {
            true => layer.sighted(whole, self.lift.get(), &keyed),
            false => (layer.lay(whole, self.lift.get()), self.lift.get()),
        };
        self.lift.set(lift.min(laid.more));
        let filled = self.guide.filled() && self.mode() != PMode::Spatial;
        let (still, turning) = laid.ground.split_at(laid.fixed.0.min(laid.ground.len()));
        still.iter().for_each(|(kind, rect)| ground::draw(paint, *kind, *rect, laid.side, filled));
        let mut field = self.field.borrow_mut();
        let mut part = |paint: &mut dyn PPaint, piece: &PPiece| {
            let key = self.key(&piece.key);
            let own = Some(()).filter(|_| piece.kind == PKind::Field).map(|_| kept(&mut field, &key));
            let on = self.aim.as_deref() == Some(key.as_str());
            let blank = own.as_ref().is_none_or(|field| field.value().is_empty());
            draw::piece(paint, piece, blank);
            if let Some(field) = own {
                field.set_frame(PRect { origin: PPoint::default(), size: PSize { width: piece.rect.size.width, height: piece.rect.size.height } });
                field.focused = on;
                field.draw(paint, piece.rect.origin);
            }
            if !piece.go.is_empty() || matches!(piece.kind, PKind::Radio | PKind::Field) {
                paint.press(piece.rect);
            }
        };
        let (fixed, moving) = laid.piece.split_at(laid.fixed.1.min(laid.piece.len()));
        fixed.iter().for_each(|piece| part(paint, piece));
        paint.clip(laid.clip);
        turning.iter().for_each(|(kind, rect)| ground::draw(paint, *kind, *rect, laid.side, filled));
        moving.iter().for_each(|piece| part(paint, piece));
        paint.unclip();
        drop(field);
        // While something asked is on its way, the wait breathes over it.
        if self.guide.busy() {
            _ = crate::pui::block::spin::spin(paint, whole);
        }
        *self.laid.borrow_mut() = laid;
    }
}

impl PView for PPath {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    /// The trail shows another screen: it is that one, from its top. The
    /// field of a step of a flow has the keys as it comes; on any other
    /// screen none has until it is pressed (a phone's keyboard stays away
    /// from a list).
    fn visit(&mut self, id: &str) -> bool {
        let known = self.table.has(id);
        if known && id != self.screen {
            self.screen = id.to_string();
            self.lift.set(0.0);
            let first = self.table.part(id).find(|line| line.part == "field").filter(|_| self.table.flow(id).is_some()).map(|line| line.row.clone());
            self.aim = first.map(|row| self.key(&row));
        }
        known
    }

    fn tick(&mut self) -> bool {
        self.guide.tick() || self.guide.busy()
    }

    fn hand(&self) -> Vec<PRect> {
        Vec::new()
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        // Nothing more is asked, or typed, until what was asked came.
        if self.guide.busy() {
            return matches!(event, PEvent::PointerDown(_) | PEvent::KeyDown(_));
        }
        match *event {
            PEvent::PointerDown(at) => {
                let Some(piece) = self.under(at.plus(self.origin.get())) else {
                    self.aim = None;
                    return false;
                };
                match piece.kind {
                    PKind::Field => {
                        self.aim = Some(self.key(&piece.key));
                        true
                    }
                    _ => self.press(&piece),
                }
            }
            // Enter does what the screen's button does.
            PEvent::KeyDown(PEvent::ENTER) => {
                let button = self.laid.borrow().piece.iter().find(|piece| piece.kind == PKind::Button).cloned();
                button.is_some_and(|piece| self.press(&piece))
            }
            PEvent::KeyDown(_) => {
                let Some(aim) = self.aim.clone() else { return false };
                let mut field = self.field.borrow_mut();
                let own = kept(&mut field, &aim);
                own.focused = true;
                own.respond(event)
            }
            PEvent::Scroll(_, by) => {
                let (lift, most) = (self.lift.get(), self.laid.borrow().more);
                self.lift.set((lift - by.y).clamp(0.0, most));
                self.lift.get() != lift
            }
            _ => false,
        }
    }
}
