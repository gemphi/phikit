//! A call in a room, over its stream, as the web's call stands there.
//! At its head the room called, what more can be done with the call,
//! and where it is in plain words (Calling..., Waiting for others,
//! Connecting..., Reconnecting...) or, once somebody is with this window
//! in it, how long it has been on; never how it is carried. Then the tiles (`tile`), a row that
//! folds where the part is narrow: a camera at four to three, a screen
//! wider, a face round; one in focus large over the rest (`lay`), each
//! with what more can be done with it at its foot (`show`). Under them
//! how loud this window's microphone hears its person, its buttons as
//! the web's call has them (mute, the camera, a screen, end the call),
//! an arrow beside the first three for their choices, and the streams
//! watched while somebody shares a screen; then what the call does with
//! them, or what the system did not give. What only this window shows
//! of the call is `watch`; its menus are `menu`, drawn by the kit.
//!
//! Every size is the theme's (`call.NAME`), every word the text
//! table's (`call.NAME`), and the pictures are the film's.

mod lay;
mod menu;
mod show;
mod tile;
mod watch;

use std::cell::{Cell, RefCell};

use appkit::pui::block::{PBand, PMenu};
use appkit::pui::core::{PDraw, PEvent, PLight, PPaint, PPoint, PRect, PView, light};
use appkit::pui::layout::fold;
use appkit::service::PTable;

use super::present::BAR;
use super::{DIM, Desk, GAP, INK, LINE, RADIUS, fit};
use crate::data;
use crate::peer::{Seen, Stage};
pub use tile::{Shown, Tile};
pub use watch::{Deed, Menu, Watch};

/// The theme's tokens: how wide a camera's tile and a screen's are at
/// most, how high each is for its width, how large a face is, the most
/// of the room's height a call takes, and how loud counts as heard.
pub const WIDE: &str = "call.tile";
pub const SCENE: &str = "call.scene";
pub const HIGH: &str = "call.tile.high";
pub const LOW: &str = "call.scene.high";
pub const FACE: &str = "call.face";
pub const SHARE: &str = "call.share";
pub const SPEAK: &str = "call.speak";

/// A press's place and what it does.
type Spot = Vec<(PRect, Deed)>;

/// The call this window is in, as the open room shows it.
pub struct Calling {
    frame: PRect,
    desk: Desk,
    /// `data/peer.tsv`: what the pictures of a call are named.
    table: PTable,
    /// Where it was drawn last, and each pill, in the window.
    origin: Cell<PPoint>,
    /// How many lines what it says took when it was drawn last.
    line: Cell<f32>,
    /// How many rows its pills took then.
    row: Cell<f32>,
    /// The share of their full size its tiles are drawn at.
    share: Cell<f32>,
    spot: RefCell<Spot>,
    /// Where each menu's control stood, for the menu to open by; where
    /// the menu open stood, and its rows.
    anchor: RefCell<Vec<(Menu, PRect)>>,
    ground: Cell<Option<PRect>>,
    menu_spot: RefCell<Spot>,
    watch: RefCell<Watch>,
    /// Whether somebody was with this window in the call it is in: once
    /// they were, a call with nobody reached is reconnecting.
    met: Cell<bool>,
}

impl Calling {
    pub fn new(desk: Desk) -> Calling {
        let (spot, anchor, menu_spot) = (RefCell::default(), RefCell::default(), RefCell::default());
        Calling { frame: PRect::default(), desk, table: PTable::read(data::PEER), origin: Cell::default(), line: Cell::new(1.0), row: Cell::new(1.0), share: Cell::new(1.0), spot, anchor, ground: Cell::default(), menu_spot, watch: RefCell::default(), met: Cell::new(false) }
    }

    /// The tiles there are now.
    pub fn tile(&self) -> Vec<Tile> {
        self.desk.tile(&self.table, self.desk.size(SPEAK))
    }

    /// What this window shows of the call now.
    pub fn watching(&self) -> Watch {
        self.watch.borrow().clone()
    }

    /// The rows of the menu open, if one is.
    fn open(&self, tile: &[Tile]) -> Option<Vec<menu::Row>> {
        let menu = self.watch.borrow().menu.clone()?;
        let seen = self.desk.calling()?;
        Some(self.menu(&menu, &seen, tile)).filter(|row| !row.is_empty())
    }

    /// A press that opens a menu, or puts it away where it is open.
    fn opens(&self, menu: Menu) -> (Deed, bool) {
        let open = self.watch.borrow().menu.as_ref() == Some(&menu);
        (Deed::Open((!open).then_some(menu)), open)
    }

    /// The pills: its icon and what it reads (`data/act.tsv`), what a
    /// press does, whether it says what is so, and the menu it opens.
    fn pill(&self, seen: &Seen) -> Vec<(String, String, Deed, bool, Option<Menu>)> {
        let tool = super::tool::Tool::read(data::ACT);
        let one = |name: &str, on: bool, deed: Deed| tool.of(name, on, &self.desk.text).map(|(icon, said)| (icon.to_string(), said.to_string(), deed, on, None));
        // The arrow beside a button has its icon alone.
        let arrow = |button: &str| {
            let menu = Menu::Button(button.to_string());
            let (deed, open) = self.opens(menu.clone());
            tool.of("pick", open, &self.desk.text).map(|(icon, _)| (icon.to_string(), String::new(), deed, open, Some(menu)))
        };
        let (watching, open) = self.opens(Menu::Watching);
        let streams = !self.streams().is_empty();
        let watched = one("watching", open, watching).filter(|_| streams).map(|pill| (pill.0, pill.1, pill.2, pill.3, Some(Menu::Watching)));
        let own = &seen.own;
        [one("hush", seen.quiet, Deed::Hush(!seen.quiet)), arrow("hush"), one("camera", own.camera, Deed::Camera(!own.camera)), arrow("camera"), one("screen", own.screen, Deed::Share(!own.screen)), arrow("screen"), watched, one("end", false, Deed::End)]
            .into_iter()
            .flatten()
            .collect()
    }

    /// Where the call is, as its head says it: the words for it, or how
    /// long it has been on once somebody is with this window in it.
    fn state(&self, seen: &Seen) -> String {
        let with = seen.far.iter().any(|far| far.stage == Stage::Connected);
        self.met.set(self.met.get() || with);
        // A direct room's person is rung while nobody else is in the call.
        let rung = seen.far.is_empty() && self.desk.plate(&self.desk.room()).is_some_and(|plate| !plate.with.is_empty());
        let word = match (with, seen.joined, seen.far.is_empty(), rung, self.met.get()) {
            (true, ..) => return self.desk.since().map(|since| format!("{:02}:{:02}", since / 60, since % 60)).unwrap_or_default(),
            (false, false, ..) => "call.state.connecting",
            (false, true, true, true, _) => "call.state.calling",
            (false, true, true, false, _) => "call.state.waiting",
            (false, true, false, _, true) => "call.state.reconnecting",
            (false, true, false, _, false) => "call.state.connecting",
        };
        self.desk.text.get(word).to_string()
    }

    /// What the call does with what this window sends; or, first, what
    /// the system did not give it.
    fn said(&self) -> String {
        let fault = self.desk.calling().and_then(|seen| seen.own.fault.first().cloned().zip(seen.own.why.first().cloned()));
        let named = fault.map(|(name, _)| self.desk.text.get(&format!("call.fault.{name}")).to_string()).filter(|said| !said.is_empty());
        named.unwrap_or_else(|| self.desk.text.get("call.live").to_string())
    }

    /// Draw the menu open by the control that opened it, inside the call.
    fn draw_menu(&self, paint: &mut dyn PPaint, every: &[Tile], bound: PRect) {
        self.ground.set(None);
        self.menu_spot.borrow_mut().clear();
        let Some(row) = self.open(every) else { return };
        let menu = self.watch.borrow().menu.clone();
        let Some(at) = self.anchor.borrow().iter().find(|(one, _)| Some(one) == menu.as_ref()).map(|(_, rect)| *rect) else { return };
        let item: Vec<_> = row.iter().map(|(item, _)| item.clone()).collect();
        let place = item.place(paint, at, bound);
        let spot = item.draw(paint, place);
        self.ground.set(Some(PRect { origin: place, size: item.size(paint) }));
        let deed = |(rect, index, step): (PRect, usize, Option<usize>)| row.get(index).and_then(|(_, deed)| deed.get(step.unwrap_or(0)).cloned()).map(|deed| (rect, deed));
        *self.menu_spot.borrow_mut() = spot.into_iter().filter_map(deed).collect();
    }
}

impl PDraw for Calling {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let every = self.tile();
        let Some(seen) = self.desk.calling().filter(|_| self.frame.size.height > 0.0) else {
            // Out of a call, the next one begins with nobody met yet.
            self.met.set(self.desk.calling().is_some() && self.met.get());
            return self.spot.borrow_mut().clear();
        };
        let (gap, line, radius, icon) = (paint.size(GAP), paint.size(LINE), paint.size(RADIUS), paint.size("icon.size"));
        let (ink, dim) = (paint.color(INK), paint.color(DIM));
        let wide = self.frame.size.width;
        self.origin.set(origin);
        self.spot.borrow_mut().clear();
        self.anchor.borrow_mut().clear();
        paint.clip(PRect { origin, size: self.frame.size });
        let inner = PRect::new(origin.x + gap / 2.0, origin.y + gap / 2.0, wide - gap, self.frame.size.height - gap);
        light::surface(paint, inner, radius, PLight::Soft, "");
        // The head: the room called, what more can be done, and where the
        // call is or how long it has been on.
        let room = self.desk.plate(&self.desk.room()).map(|plate| plate.label).unwrap_or_default();
        let state = self.state(&seen);
        let top = origin.y + gap;
        let end = origin.x + wide - gap * 1.5 - paint.measure(&state);
        paint.text(PPoint::new(origin.x + gap * 1.5, top), &fit(&room, end - origin.x - gap * 3.0 - icon, paint), ink);
        paint.text(PPoint::new(end, top), &state, dim);
        self.more(paint, PRect::new(end - gap / 2.0 - icon, top + (line - icon) / 2.0, icon, icon), Menu::Head);
        let tile = self.watch.borrow().view(every.clone());
        let (rect, tiles) = self.lay(&tile, wide - gap, self.share.get());
        let from = PPoint::new(origin.x + gap / 2.0, top + line + gap / 2.0);
        for (one, rect) in tile.iter().zip(rect) {
            self.show(paint, one, PRect::new(from.x + rect.origin.x, from.y + rect.origin.y, rect.size.width, rect.size.height), &every);
        }
        if tile.is_empty() {
            paint.text(PPoint::new(origin.x + gap * 1.5, from.y), &self.desk.text.get("call.bare.none").to_string(), dim);
        }
        // How loud this window's person is, as far along as they are loud.
        let (left, inside, bar) = (origin.x + gap * 1.5, wide - gap * 3.0, paint.size(BAR));
        let mut next = from.y + tiles + gap;
        light::label(paint, PRect::new(left, next, inside, bar), bar / 2.0, PLight::Soft, false, "");
        let loud = seen.own.level.clamp(0.0, 1.0) * inside;
        if loud >= 1.0 {
            light::label(paint, PRect::new(left, next, loud, bar), bar / 2.0, PLight::Strong, false, "");
        }
        next += bar + gap / 2.0;
        // Its buttons: the kit's band, tightened to the room it has.
        let list = self.pill(&seen);
        let pill: Vec<(&str, &str, bool)> = list.iter().map(|(icon, label, _, so, _)| (icon.as_str(), label.as_str(), *so)).collect();
        let drawn = pill.draw_in(paint, PPoint::new(left, next), inside);
        for (rect, (.., deed, _, menu)) in drawn.into_iter().zip(list) {
            self.anchor.borrow_mut().extend(menu.map(|menu| (menu, rect)));
            self.spot.borrow_mut().push((rect, deed));
        }
        self.row.set(1.0);
        next += line + gap + gap / 2.0;
        // What it says is broken to fit; the next frame makes room for
        // as many lines as it took.
        let said = fold(&self.said(), inside, &|text| paint.measure(text));
        for (index, text) in said.iter().enumerate() {
            paint.text(PPoint::new(left, next + index as f32 * line), text, dim);
        }
        self.line.set(said.len() as f32);
        self.draw_menu(paint, &every, inner);
        paint.unclip();
    }
}

impl PView for Calling {
    /// Where a press on it does something.
    fn hand(&self) -> Vec<PRect> {
        self.menu_spot.borrow().iter().chain(self.spot.borrow().iter()).map(|(rect, _)| *rect).collect()
    }

    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    fn respond(&mut self, event: &PEvent) -> bool {
        let PEvent::PointerDown(at) = *event else { return false };
        // A pill keeps where it was drawn in the window; a press comes
        // in this part's own measure.
        let place = at.plus(self.origin.get());
        let find = |spot: &Spot| spot.iter().find(|(rect, _)| rect.contains(place)).map(|(_, deed)| deed.clone());
        let in_menu = find(&self.menu_spot.borrow());
        let on_ground = self.ground.get().is_some_and(|ground| ground.contains(place));
        // A press on the menu does what its row says; anywhere else it
        // puts the menu away first.
        match (in_menu, on_ground) {
            (Some(deed), _) => self.act(deed),
            (None, true) => {}
            (None, false) => {
                self.watch.borrow_mut().menu = None;
                let Some(deed) = find(&self.spot.borrow()) else { return self.ground.take().is_some() };
                self.act(deed);
            }
        }
        true
    }
}
