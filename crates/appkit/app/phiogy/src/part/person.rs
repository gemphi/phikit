//! A person, beside the room: the one profile the web's room shows on
//! a press of a face (`profileOf` in
//! `puikit/app/phi-kit/src/blocks/Room.tsx`). The picture over it,
//! their face, name, handle, what they are there and whether they are
//! about; what they say of themself and their tags; what to do (write
//! to them, follow them, mute them, which keeps what they said out of
//! the streams); since when they are a member; and under it their tabs
//! as Phiegg's profile has them, the kit's form `profile`
//! (`person/held.rs`, `data/profile.tsv`): info, pictures, PFTs, items,
//! drops, trail, stats, clubs, spaces, links, each a grid with its
//! layout, filter and order. The way back to who is here is at its head.
//!
//! Its controls are rows of `data/act.tsv`; its words `person.*` in
//! `data/text.tsv`.
//!
//! As a page of the trail (`Person::paged`, the modal `person`), it is
//! the person whose id the trail names, not the one beside the room: its
//! head is appkit's (the way back, the crumbs, Expand at a desk), their
//! picture runs the whole width a third of the page high, and under what
//! can be done with them stand their hosts, each a press away (another
//! page on the trail).

mod card;
mod pop;
mod held;

use std::cell::{Cell, RefCell};

use appkit::pui::block::PBand;
use appkit::pui::core::{PDraw, PEvent, PFit, PPaint, PPoint, PRect, PView};
use appkit::pui::form::PForm;
use appkit::pui::layout::section_toned;
use appkit::pui::state::PState;

use super::{Desk, GAP, Tool, bond};
use appkit::pui::window::{PDeed, PStep};
use crate::data;
use crate::site::Member;

/// The theme's tokens: how large the face is, and how many times as
/// wide as high the picture over the profile is.
pub const FACE: &str = "person.face";
pub const BANNER: &str = "person.banner";
/// The rows of `data/act.tsv` it draws.
pub const BACK: &str = "back";
pub const WIDE: &str = "wide";
pub const MESSAGE: &str = "message";
pub const FOLLOW: &str = "follow";
pub const QUIET: &str = "quiet";
pub const MORE: &str = "more";
/// The pages of the trail a person and a host are, as `data/modal.tsv`
/// names them.
pub const PAGE: &str = "person";
pub const PLACE: &str = "place";
/// The theme's token for how much of the page's height their picture
/// takes, as a page.
pub const HERO: &str = "person.hero";

/// What a press on the profile does.
#[derive(Debug, Clone, PartialEq, Eq)]
enum Act {
    Back,
    Wide,
    Big,
    Message(String),
    Bond,
    Follow,
    Mute,
    /// Their more menu, a screen of the path (`way/more.rs`).
    More,
    /// One of their hosts, by its id and its name: another page.
    Host(String, String),
}

/// A person, beside the room.
pub struct Person {
    frame: PRect,
    desk: Desk,
    tool: Tool,
    origin: Cell<PPoint>,
    spot: RefCell<Vec<(PRect, Act)>>,
    /// Their tabs, under who they are: where they begin, down the pane,
    /// and how far who they are is scrolled away over them.
    form: RefCell<PForm>,
    under: Cell<f32>,
    lift: Cell<f32>,
    /// How far down its head row ends: the way back and Expand stay in
    /// sight there while who they are scrolls away under it.
    fixed: Cell<f32>,
    /// Whether their face fills the column's width, and where the arrow
    /// that says so was drawn.
    big: Cell<bool>,
    grow: Cell<PRect>,
    /// Whether it is the card floating over the room (person/pop.rs), and
    /// where it floated when it was drawn last, in the window.
    pop: bool,
    placed: Cell<PRect>,
    /// Whether it is a page of the trail, and whose: the id the trail
    /// told it.
    paged: bool,
    own: std::rc::Rc<RefCell<Option<String>>>,
}

impl Person {
    pub fn new(desk: Desk) -> Person {
        let form = RefCell::new(held::form(&desk));
        Person { frame: PRect::default(), desk, tool: Tool::read(data::ACT), origin: Cell::default(), spot: RefCell::default(), form, under: Cell::default(), lift: Cell::default(), fixed: Cell::default(), big: Cell::default(), grow: Cell::default(), pop: false, placed: Cell::default(), paged: false, own: std::rc::Rc::default() }
    }

    /// The pages of the trail a person and a host are, for the app.
    pub const PAGE: &'static str = PAGE;
    pub const PLACE: &'static str = PLACE;

    /// The person as a page of the trail.
    pub fn paged(desk: Desk) -> Person {
        let own = std::rc::Rc::<RefCell<Option<String>>>::default();
        let form = RefCell::new(held::form_of(&desk, Some(own.clone())));
        Person { paged: true, own, form, ..Person::new(desk) }
    }

    /// Who it is about: as a page, whom the trail names; else the one
    /// beside the room.
    fn who(&self) -> Option<Member> {
        let id = match self.paged {
            true => self.own.borrow().clone()?,
            false => self.desk.now.who.borrow().clone()?,
        };
        self.desk.person(&id)
    }

    /// The hosts they are in: those with a room that lists them, or
    /// that a space of theirs names. Each by its id, its name and its
    /// icon.
    pub fn hosts(&self, one: &Member) -> Vec<(String, String, String)> {
        let named = |venue: &crate::site::Venue| one.space.iter().any(|space| *space == venue.id || *space == venue.label);
        let listed = |venue: &crate::site::Venue| venue.plate.iter().any(|plate| plate.member.contains(&one.id));
        let venue = self.desk.site.venue.iter().filter(|venue| named(venue) || listed(venue));
        venue.map(|venue| (venue.id.clone(), venue.label.clone(), self.desk.icon(&venue.icon).to_string())).collect()
    }

    /// The colour their picture has on the whole, for the card's ground:
    /// the picture over the profile, else their face.
    fn tone(&self, paint: &dyn PPaint, one: &Member) -> Option<appkit::pui::core::PColor> {
        let face = self.desk.site.face(&one.id);
        let banner = Some(one.banner.as_str()).filter(|banner| !banner.is_empty()).and_then(|banner| paint.tone(banner, PFit::Cover));
        banner.or_else(|| face.and_then(|cell| paint.tone(&cell.sheet, PFit::Cell { column: cell.column, index: cell.index })))
    }

    /// What can be done with somebody, in order: write to them; the one
    /// step their standing as a friend allows (ask, take the request back,
    /// accept, part - lit while they are friends or were asked); follow
    /// them; mute them; and More, their menu. Each a control of `data/act.tsv` as a pill (icon,
    /// word, whether it is on) and what a press on it does. Nothing for
    /// the person themself. The profile and its floating card draw these.
    fn deeds<'a>(&'a self, one: &Member) -> Vec<((&'a str, &'a str, bool), Act)> {
        let text = &self.desk.text;
        let other = one.id != self.desk.site.me;
        let stand = self.desk.bond(&one.id);
        let all = [
            (MESSAGE, Act::Message(self.desk.direct_room(&one.id)), false),
            (bond::step(&stand), Act::Bond, matches!(stand.as_str(), bond::WITH | bond::SENT)),
            (FOLLOW, Act::Follow, self.desk.follows(&one.id)),
            (QUIET, Act::Mute, self.desk.muted(&one.id)),
            (MORE, Act::More, false),
        ];
        all.into_iter().filter(|_| other).filter_map(|(name, act, on)| self.tool.of(name, on, text).map(|(icon, word)| ((icon, word, on), act))).collect()
    }
}

impl PDraw for Person {
    /// The pane is made of the kit's blocks, in sections, each on a
    /// ground of its own: the way back; who they are; what can be done
    /// with them; and their tabs, the kit's form, in the room left.
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        if self.pop {
            return self.draw_pop(paint, origin);
        }
        let Some(one) = self.who() else { return };
        let (gap, text) = (paint.size(GAP), &self.desk.text);
        let (left, wide) = (origin.x + gap, (self.frame.size.width - gap * 2.0).max(0.0));
        let mut spot = Vec::new();
        self.origin.set(origin);
        paint.clip(PRect { origin, size: self.frame.size });
        let begin = origin.y + gap / 2.0;
        // The way back, and what this is; at the end, widen it over the
        // room to see everything while talking, or put it back beside.
        // As a page, the head row is appkit's: the page's own head.
        let back: Vec<(&str, &str, bool)> = self.tool.of(BACK, false, text).map(|(icon, _)| (icon, text.get("person.title"), false)).into_iter().filter(|_| !self.paged).collect();
        spot.extend(back.draw(paint, PPoint::new(left, begin)).into_iter().map(|rect| (rect, Act::Back)));
        let widened = self.desk.now.wide.get();
        let widen: Vec<(&str, &str, bool)> = self.tool.of(WIDE, widened, text).map(|(icon, word)| (icon, word, widened)).into_iter().filter(|_| !self.paged).collect();
        spot.extend(widen.draw_end(paint, PPoint::new(left + wide, begin)).into_iter().map(|rect| (rect, Act::Wide)));
        // Under the head row, who they are scrolls away first.
        let fixed = match self.paged {
            true => begin,
            false => begin + back.high(paint) + gap * 0.75,
        };
        self.fixed.set(fixed - origin.y);
        paint.unclip();
        paint.clip(PRect::new(origin.x, fixed, self.frame.size.width, (self.frame.size.height - (fixed - origin.y)).max(0.0)));
        let from = fixed - self.lift.get();
        // Who they are, as Phiegg's card has it (person/card.rs).
        let tone = self.tone(paint, &one);
        let mut top = section_toned(paint, PPoint::new(left, from), wide, tone, &mut |paint| self.card(paint, PPoint::new(left, from), wide, &one)) + gap * 0.75;
        spot.push((self.grow.get(), Act::Big));
        // What can be done: write to them, befriend them, follow them,
        // mute them.
        let deed = self.deeds(&one);
        let pill: Vec<(&str, &str, bool)> = deed.iter().map(|(pill, _)| *pill).collect();
        // As many on a line as the column is wide, the rest under them.
        let (rect, high) = pill.draw_lines(paint, PPoint::new(left, top), wide);
        spot.extend(rect.into_iter().zip(deed.into_iter().map(|(_, act)| act)));
        top += match pill.is_empty() {
            true => 0.0,
            false => high + gap / 2.0,
        };
        // As a page, their hosts: each a press away, another page.
        let host: Vec<(String, String, String)> = self.hosts(&one).into_iter().filter(|_| self.paged).collect();
        let pill: Vec<(&str, &str, bool)> = host.iter().map(|(_, label, icon)| (icon.as_str(), label.as_str(), false)).collect();
        let (rect, high) = pill.draw_lines(paint, PPoint::new(left, top), wide);
        spot.extend(rect.into_iter().zip(host.iter().map(|(id, label, _)| Act::Host(id.clone(), label.clone()))));
        top += match pill.is_empty() {
            true => 0.0,
            false => high + gap / 2.0,
        };
        paint.unclip();
        // Their tabs, the kit's form, in the room under all that; who they
        // are scrolls away over them first.
        let under = (top - origin.y).max(self.fixed.get());
        self.under.set(under);
        self.lift.set(self.lift.get().clamp(0.0, (under + self.lift.get() - self.fixed.get()).max(0.0)));
        let mut form = self.form.borrow_mut();
        form.set_frame(PRect::new(self.frame.origin.x, self.frame.origin.y + under, self.frame.size.width, (self.frame.size.height - under).max(0.0)));
        form.draw(paint, PPoint::new(origin.x, origin.y + under));
        *self.spot.borrow_mut() = spot;
    }
}

impl PView for Person {
    /// Where a press on it does something.
    fn hand(&self) -> Vec<PRect> {
        let mut hand: Vec<PRect> = self.spot.borrow().iter().map(|(rect, _)| *rect).collect();
        hand.extend(self.form.borrow().hand());
        hand
    }

    fn tick(&mut self) -> bool {
        self.form.get_mut().tick()
    }

    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    /// As a page: the trail names whom it is about now. All of it is
    /// theirs from the top: who they are is in sight again.
    fn visit(&mut self, id: &str) -> bool {
        self.lift.set(0.0);
        *self.own.borrow_mut() = Some(id.to_string());
        self.paged
    }

    /// A swipe steps their tabs.
    fn swipe(&mut self, way: i32) -> bool {
        self.form.get_mut().swipe(way)
    }

    /// What lies under who they are is the form's: told it as it stands
    /// there. A press over it is the profile's own.
    fn respond(&mut self, event: &PEvent) -> bool {
        // The floating card: a press on it or outside it, and Escape.
        match (self.pop, *event) {
            (true, PEvent::PointerDown(at)) => return self.press_pop(at.plus(self.origin.get())),
            (true, PEvent::KeyDown(PEvent::ESCAPE)) => return self.desk.now.card.borrow_mut().take().is_some(),
            (true, _) => return false,
            (false, _) => {}
        }
        let under = self.under.get();
        let below = |at: PPoint| (at.y >= under).then(|| at.minus(PPoint::new(0.0, under)));
        // A scroll down lifts who they are away first, then scrolls the
        // tabs; up, the tabs first, then who they are comes back.
        if let PEvent::Scroll(at, by) = *event {
            let (lift, most) = (self.lift.get(), (under + self.lift.get() - self.fixed.get()).max(0.0));
            let form = self.form.get_mut();
            let place = at.minus(PPoint::new(0.0, under));
            return match by.y < 0.0 {
                true if lift < most => {
                    self.lift.set((lift - by.y).min(most));
                    true
                }
                true => form.respond(&PEvent::Scroll(place, by)),
                false => form.respond(&PEvent::Scroll(place, by)) || {
                    self.lift.set((lift - by.y).max(0.0));
                    lift > 0.0
                },
            };
        }
        let told = match *event {
            PEvent::PointerDown(at) => below(at).map(PEvent::PointerDown),
            PEvent::PointerMove(at) => below(at).map(PEvent::PointerMove),
            // It has no line to type: keys are the window's (Escape).
            _ => None,
        };
        if let Some(told) = told {
            return self.form.get_mut().respond(&told);
        }
        match *event {
            PEvent::PointerDown(at) => {
                let place = at.plus(self.origin.get());
                let Some(act) = self.spot.borrow().iter().find(|(rect, _)| rect.contains(place)).map(|(_, act)| act.clone()) else { return false };
                let who = self.who().map(|one| one.id).unwrap_or_default();
                match act {
                    Act::Back => {
                        *self.desk.now.who.borrow_mut() = None;
                        self.desk.now.wide.set(false);
                    }
                    Act::Wide => self.desk.now.wide.set(!self.desk.now.wide.get()),
                    Act::Big => self.big.set(!self.big.get()),
                    Act::Message(room) => _ = self.desk.show(&room),
                    Act::Bond => self.desk.befriend(&who),
                    Act::Follow => self.desk.follow(&who),
                    Act::Mute => self.desk.mute(&who),
                    Act::More => {
                        self.desk.shelf.set(super::way::more::WHO, &who);
                        self.desk.wish.borrow_mut().push(super::Way::step(super::way::more::MORE));
                    }
                    Act::Host(id, label) => self.desk.wish.borrow_mut().push(PDeed::Go(PStep::new(PLACE, &id, &label))),
                }
                true
            }
            _ => false,
        }
    }
}
