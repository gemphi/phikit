//! A person, beside the room: the one profile the web's room shows on
//! a press of a face (`profileOf` in
//! `puikit/app/phi-kit/src/blocks/Room.tsx`), laid as the user asked on
//! 7 December 2026: a column of three. At its top the head row (their
//! face, their name and line, the marks: the one friendship step and
//! More), still while the rest scrolls; in its middle who they are and
//! their sections, each on a ground of its own under its plural name
//! (Facts, Pictures, Hosts, Spaces, Links and the rest Phiegg's profile
//! has: `person/held.rs`, `data/profile.tsv`), never tabs; at its foot
//! the row of what to do: Follow, Chat, Mute. The way back to who is
//! here is at its head. It comes in sliding, as a drawer does
//! (`room.rs`).
//!
//! Its controls are rows of `data/act.tsv`; its words `person.*` in
//! `data/text.tsv`.
//!
//! As a page of the trail (`Person::paged`, the modal `person`), it is
//! the person whose id the trail names, not the one beside the room: its
//! head is appkit's (the way back, the crumbs, Expand at a desk), their
//! picture runs the whole width a third of the page high, and the same
//! column stands under it.

mod card;
mod held;
mod pop;

use std::cell::{Cell, RefCell};

use appkit::pui::block::PBand;
use appkit::pui::core::light::label;
use appkit::pui::core::{PDraw, PEvent, PFit, PLight, PPaint, PPoint, PRect, PView};
use appkit::pui::form::PForm;
use appkit::pui::layout::{section, section_toned};
use appkit::pui::state::PState;

use super::{Desk, GAP, RADIUS, Tool, bond};
use crate::data;
use crate::site::Member;

/// The theme's token: how large the face is in the head row.
pub const HEAD: &str = "person.head";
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
    /// The floating card's arrow: them whole, as a page.
    Big,
    Message(String),
    Bond,
    Follow,
    Mute,
    /// Their more menu, a screen of the path (`way/more.rs`).
    More,
}

/// A person, beside the room.
pub struct Person {
    frame: PRect,
    desk: Desk,
    tool: Tool,
    origin: Cell<PPoint>,
    spot: RefCell<Vec<(PRect, Act)>>,
    /// Their sections, under who they are: where they begin, down the
    /// pane, and how far who they are is scrolled away over them.
    form: RefCell<PForm>,
    under: Cell<f32>,
    lift: Cell<f32>,
    /// How far down the head ends: the way back, Expand and the head row
    /// stay in sight there while who they are scrolls away under it.
    fixed: Cell<f32>,
    /// Where the foot row begins, down the pane: the sections end there.
    foot: Cell<f32>,
    /// Where the floating card's arrow was drawn.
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
        Person { frame: PRect::default(), desk, tool: Tool::read(data::ACT), origin: Cell::default(), spot: RefCell::default(), form, under: Cell::default(), lift: Cell::default(), fixed: Cell::default(), foot: Cell::default(), grow: Cell::default(), pop: false, placed: Cell::default(), paged: false, own: std::rc::Rc::default() }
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
    /// them; mute them; and More, their menu. Each a control of
    /// `data/act.tsv` as a pill (icon, word, whether it is on) and what a
    /// press on it does. Nothing for the person themself. The floating
    /// card draws these in a row; the profile splits them between its
    /// head (`marks`) and its foot (`foot_deeds`).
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

    /// The marks, icons alone: the friendship step and More; on the
    /// floating card the arrow that opens them whole first. Beside the
    /// room they stand at the end of the way back's row, before Expand;
    /// as a page and on the card, at the end of the head row.
    fn marks<'a>(&'a self, one: &Member) -> Vec<((&'a str, &'a str, bool), Act)> {
        let arrow = Some((("arrow-right", "", false), Act::Big)).filter(|_| self.pop);
        let icon = self.deeds(one).into_iter().filter(|(_, act)| matches!(act, Act::Bond | Act::More)).map(|((icon, _, on), act)| ((icon, "", on), act));
        arrow.into_iter().chain(icon).collect()
    }

    /// The foot's row: Follow, Chat lit as the one that matters, Mute.
    fn foot_deeds<'a>(&'a self, one: &Member) -> Vec<((&'a str, &'a str, bool), Act)> {
        let mut deed: Vec<_> = self.deeds(one).into_iter().filter(|(_, act)| matches!(act, Act::Message(_) | Act::Follow | Act::Mute)).collect();
        deed.sort_by_key(|(_, act)| match act {
            Act::Follow => 0,
            Act::Message(_) => 1,
            _ => 2,
        });
        deed.into_iter().map(|((icon, word, on), act)| ((icon, word, on || matches!(act, Act::Message(_))), act)).collect()
    }

    /// Do what a press on the profile asked.
    fn act(&self, act: Act, who: &str) {
        match act {
            Act::Back => {
                *self.desk.now.who.borrow_mut() = None;
                self.desk.now.wide.set(false);
            }
            Act::Wide => self.desk.now.wide.set(!self.desk.now.wide.get()),
            Act::Big => {}
            Act::Message(room) => _ = self.desk.show(&room),
            Act::Bond => self.desk.befriend(who),
            Act::Follow => self.desk.follow(who),
            Act::Mute => self.desk.mute(who),
            Act::More => {
                self.desk.shelf.set(super::way::more::WHO, who);
                self.desk.wish.borrow_mut().push(super::Way::step(super::way::more::MORE));
            }
        }
    }
}

impl PDraw for Person {
    /// The column of three: the head, still; who they are and their
    /// sections, which scroll; the foot, still.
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
        let mut top = origin.y + gap / 2.0;
        // The way back, and what this is; at the end, widen it over the
        // room to see everything while talking, or put it back beside.
        // As a page, the head row is appkit's: the page's own head.
        if !self.paged {
            let back: Vec<(&str, &str, bool)> = self.tool.of(BACK, false, text).map(|(icon, _)| (icon, text.get("person.title"), false)).into_iter().collect();
            spot.extend(back.draw(paint, PPoint::new(left, top)).into_iter().map(|rect| (rect, Act::Back)));
            let widened = self.desk.now.wide.get();
            let mark = self.marks(&one);
            let widen: Vec<((&str, &str, bool), Act)> = mark.into_iter().chain(self.tool.of(WIDE, widened, text).map(|(icon, word)| ((icon, word, widened), Act::Wide))).collect();
            let pill: Vec<(&str, &str, bool)> = widen.iter().map(|(pill, _)| *pill).collect();
            spot.extend(pill.draw_end(paint, PPoint::new(left + wide, top)).into_iter().zip(widen.into_iter().map(|(_, act)| act)));
            top += back.high(paint) + gap * 0.75;
        }
        // The head row, on a ground of its own; as a page it stands under
        // their picture, and scrolls with it.
        let fixed = match self.paged {
            true => top,
            false => {
                // The section draws the head twice, measuring first: the
                // marks are those of the drawing that counts, the last.
                let mark = RefCell::new(Vec::new());
                let end = section(paint, PPoint::new(left, top), wide, &mut |paint| {
                    let (end, drawn) = self.head(paint, PPoint::new(left, top), wide, &one, false);
                    *mark.borrow_mut() = drawn;
                    end
                });
                spot.extend(mark.into_inner());
                end + gap * 0.75
            }
        };
        self.fixed.set(fixed - origin.y);
        // The foot row, still at the bottom.
        let foot = origin.y + self.frame.size.height - self.foot_high(paint) - gap / 2.0;
        self.foot.set(foot - origin.y);
        paint.unclip();
        paint.clip(PRect::new(origin.x, fixed, self.frame.size.width, (foot - fixed).max(0.0)));
        let from = fixed - self.lift.get();
        // Who they are, on a ground the colour of their picture.
        let mut drawn = |paint: &mut dyn PPaint| match self.paged {
            true => self.card(paint, PPoint::new(left, from), wide, &one),
            false => self.about(paint, PPoint::new(left, from), wide, &one),
        };
        let tone = self.tone(paint, &one);
        let under = section_toned(paint, PPoint::new(left, from), wide, tone, &mut drawn) + gap * 0.75;
        paint.unclip();
        // Their sections, in the room between; who they are scrolls away
        // over them first.
        let under = (under - origin.y).max(self.fixed.get());
        self.under.set(under);
        self.lift.set(self.lift.get().clamp(0.0, (under + self.lift.get() - self.fixed.get()).max(0.0)));
        let mut form = self.form.borrow_mut();
        form.set_frame(PRect::new(self.frame.origin.x, self.frame.origin.y + under, self.frame.size.width, (self.foot.get() - under).max(0.0)));
        paint.clip(PRect::new(origin.x, origin.y + under, self.frame.size.width, (self.foot.get() - under).max(0.0)));
        form.draw(paint, PPoint::new(origin.x, origin.y + under));
        paint.unclip();
        let radius = paint.size(RADIUS);
        label(paint, PRect::new(origin.x, foot - gap / 4.0, self.frame.size.width, self.frame.size.height - (foot - origin.y) + gap / 4.0), radius, PLight::Rest, true, "");
        spot.extend(self.foot(paint, PPoint::new(left, foot), wide, &one));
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

    /// What lies between who they are and the foot is the sections':
    /// told it as it stands there. A press on the head or the foot is the
    /// profile's own.
    fn respond(&mut self, event: &PEvent) -> bool {
        // The floating card: a press on it or outside it, and Escape.
        match (self.pop, *event) {
            (true, PEvent::PointerDown(at)) => return self.press_pop(at.plus(self.origin.get())),
            (true, PEvent::KeyDown(PEvent::ESCAPE)) => return self.desk.now.card.borrow_mut().take().is_some(),
            (true, _) => return false,
            (false, _) => {}
        }
        let (under, foot) = (self.under.get(), self.foot.get());
        let below = |at: PPoint| (at.y >= under && at.y < foot).then(|| at.minus(PPoint::new(0.0, under)));
        // A scroll down lifts who they are away first, then scrolls the
        // sections; up, the sections first, then who they are comes back.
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
        if let PEvent::PointerDown(at) = *event {
            let place = at.plus(self.origin.get());
            let act = self.spot.borrow().iter().find(|(rect, _)| rect.contains(place)).map(|(_, act)| act.clone());
            if let Some(act) = act {
                let who = self.who().map(|one| one.id).unwrap_or_default();
                self.act(act, &who);
                return true;
            }
        }
        let told = match *event {
            PEvent::PointerDown(at) => below(at).map(PEvent::PointerDown),
            PEvent::PointerMove(at) => below(at).map(PEvent::PointerMove),
            // It has no line to type: keys are the window's (Escape).
            _ => None,
        };
        told.is_some_and(|told| self.form.get_mut().respond(&told))
    }
}
