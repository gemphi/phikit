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

mod atlas;
mod bar;
mod collection;
mod column;
mod draw;
mod flow;
mod fold;
mod gallery;
mod ground;
mod guide;
mod lay;
mod list;
mod menu;
mod part;
mod pick;
mod press;
mod row;
mod shown;
mod table;
mod view;

pub use guide::{PGuide, PPlain};
pub use lay::{PGround, PLaid, PLayer};
pub use part::{ICON, PKind, PPiece};
pub use pick::PPicks;
pub use table::{PLine, PThird, PRecord, PScreens};

use std::cell::{Cell, RefCell};
use std::rc::Rc;

use crate::pui::control::{PControl, PField};
use crate::pui::core::light::ground;
use crate::pui::core::{PDraw, PMode, PPaint, PPoint, PRect, PSize, PView};
use crate::pui::window::{PDeed, PStep, PWish};

/// The words a table writes for the way back, and before a layout and a
/// surface a person chooses.
pub const BACK: &str = "back";
pub const MODE: &str = "mode";
pub const SURFACE: &str = "surface";
/// What a go begins with that is a link, not a screen.
pub const LINK: &str = "link:";
/// How many of the theme's beats a caret shows for, and then is gone for.
pub(super) const BLINK: u64 = 2;
/// How far the wheel is turned, in the pixels a window says it turned
/// by, for the map to stand twice as far apart, and how far out it zooms
/// at the most (the map never zooms in past its own size).
pub(super) const ZOOM_TURN: f32 = 240.0;
pub(super) const ZOOM_MOST: f32 = 4.0;
/// The two rows a hold on a line floats, by their names.
/// The row of a screen that is a talk: what was said, the newest last.
pub(super) const TALK: &str = "talk";
pub const COPY: &str = "copy";
pub const PASTE: &str = "paste";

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
    /// Whether what scrolls keeps to its foot: a talk (a row of that
    /// name) opens at what was said last and follows what is said next,
    /// until a person turns it back to read; at its foot again, it
    /// follows again.
    foot: Cell<bool>,
    /// Where a map is panned to, how far it is zoomed, and the drag that
    /// pans it: where the pointer went down and where the map stood then.
    pan: Cell<PPoint>,
    zoom: Cell<f32>,
    grab: Cell<Option<(PPoint, PPoint)>>,
    origin: Cell<PPoint>,
    /// The beats since the line that has the keys last took one: its
    /// caret shows on the even pairs, so it blinks.
    pulse: Cell<u64>,
    /// The line a hold floats Copy and Paste beside, and where; and the
    /// words those two rows read, the app's own.
    menu: Option<(String, PRect)>,
    word: [String; 2],
    /// How high it was and which line had the keys when last drawn.
    seen: RefCell<(f32, Option<String>)>,
}

impl PPath {
    /// The path as the page `page` of the trail, on its first screen.
    pub fn new(page: &str, first: &str, table: Rc<PScreens>, guide: Rc<dyn PGuide>, wish: PWish) -> PPath {
        PPath { frame: PRect::default(), table, guide, wish, page: page.to_string(), screen: first.to_string(), field: RefCell::default(), aim: None, laid: RefCell::default(), lift: Cell::default(), foot: Cell::default(), pan: Cell::default(), zoom: Cell::new(1.0), grab: Cell::default(), origin: Cell::default(), pulse: Cell::default(), menu: None, word: [COPY.to_string(), PASTE.to_string()], seen: RefCell::default() }
    }

    /// The layout: the one the person chose, else what the width says.
    pub fn mode(&self) -> PMode {
        self.guide.mode().unwrap_or_else(|| PMode::of_width(self.frame.size.width))
    }

    /// The screen shown, by its own name.
    pub fn screen(&self) -> &str {
        &self.screen
    }

    /// The kind a map screen places, where the screen shown is one: a map
    /// pans and zooms where a column scrolls (`atlas.rs`).
    pub(super) fn atlas_kind(&self) -> Option<String> {
        let shown = self.table.version(&self.screen, self.mode());
        self.table.part(&shown).find_map(|line| line.part.strip_prefix(atlas::MAP).map(str::to_string))
    }

    /// What a field of the screen shown is kept under: the screen, then
    /// the field's row.
    fn key(&self, row: &str) -> String {
        format!("{}/{row}", self.screen)
    }

    /// What was typed into the field of that row of the screen shown.
    pub fn typed(&self, row: &str) -> String {
        self.typed_as(&self.key(row))
    }

    /// What was typed in the line of that key.
    fn typed_as(&self, key: &str) -> String {
        self.field.borrow().iter().find(|(known, _)| *known == key).map(|(_, field)| field.value()).unwrap_or_default()
    }

    /// With the app's own words for the two rows a hold on a line floats.
    pub fn worded(mut self, copy: &str, paste: &str) -> PPath {
        self.word = [copy.to_string(), paste.to_string()];
        self
    }

    /// The step of the trail a screen is.
    pub fn step(page: &str, screen: &str) -> PDeed {
        PDeed::Go(PStep::new(page, screen, screen))
    }
}

/// The field kept under that name, made the first time it is asked for:
/// one that stands in a box something else drew.
pub(super) fn kept<'a>(field: &'a mut Vec<(String, PField)>, key: &str) -> &'a mut PField {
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
        // What is typed into a collection's search is what it shows.
        self.guide.pick(gallery::FOUND, &self.typed(gallery::FIND));
        let layer = PLayer { paint: &*paint, table: &self.table, guide: self.guide.as_ref(), screen: &shown, mode: self.mode() };
        // Where its room changed (a phone's keyboard came up) or the keys
        // went to another line, the line that has them is turned into
        // sight (`column.rs`); after that a person scrolls as they like.
        // A map pans and zooms where a column scrolls: it is laid as it
        // stands (`atlas.rs`), not turned into the sight of a line.
        let (laid, lift) = match layer.maps() {
            Some(_) => (layer.atlas(whole, self.pan.get(), self.zoom.get().max(1.0)), 0.0),
            None => {
                let now = (whole.size.height, self.aim.clone());
                let keyed = |piece: &PPiece| piece.kind == PKind::Field && self.aim.as_deref() == Some(self.key(&piece.key).as_str());
                match self.seen.replace(now.clone()) != now {
                    true => layer.sighted(whole, self.lift.get(), &keyed),
                    false => (layer.lay(whole, self.lift.get()), self.lift.get()),
                }
            }
        };
        // A talk at its foot stays there as it grows: laid again from
        // its foot where more was said than is in sight.
        let (laid, lift) = match self.foot.get() && layer.maps().is_none() && laid.more > lift {
            true => (layer.lay(whole, laid.more), laid.more),
            false => (laid, lift),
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
                // The caret is in sight two beats of every four: it blinks.
                field.blink = (self.pulse.get() / BLINK) % 2 == 0;
                field.draw(paint, piece.rect.origin);
            }
            if !piece.go.is_empty() || matches!(piece.kind, PKind::Radio | PKind::Field | PKind::Tab | PKind::Icon | PKind::Cell) {
                paint.press(piece.rect);
            }
        };
        let (fixed, moving) = laid.piece.split_at(laid.fixed.1.min(laid.piece.len()));
        fixed.iter().for_each(|piece| part(paint, piece));
        paint.clip(laid.clip);
        turning.iter().for_each(|(kind, rect)| ground::draw(paint, *kind, *rect, laid.side, filled));
        moving.iter().for_each(|piece| part(paint, piece));
        paint.unclip();
        // What floats is over everything: an open menu.
        laid.lid.iter().for_each(|(kind, rect)| ground::draw(paint, *kind, *rect, laid.side, filled));
        laid.over.iter().for_each(|piece| part(paint, piece));
        drop(field);
        // While something asked is on its way, the wait breathes over it.
        if self.guide.busy() {
            _ = crate::pui::block::spin::spin(paint, whole);
        }
        *self.laid.borrow_mut() = laid;
    }
}
