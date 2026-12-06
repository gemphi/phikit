//! The pages of the trail on the stage (`window/trail.rs`): where the
//! page on top stands, how it slides in and out, its crumbs, and the
//! gestures a phone is used by. A page opened slides in from the right
//! (or the left, or out of the middle, as its table says) over all that
//! was shown, which is then not drawn; the way back slides it out fast
//! the way it came. A swipe across steps the tabs under the finger, and
//! on a page that has none to step, one to the right goes back. Pulled
//! down at its head a page shows every step of its trail as crumbs, a
//! press away. A sheet pulled up at its head is as large as the window;
//! pulled down it is a third again, or goes.

use super::PStage;
use crate::pui::core::light::label;
use crate::pui::core::{PEvent, PLight, PPaint, PPoint, PRect, PSize, show};
use crate::pui::window::{PDeed, PFrom, PLevel, PModal, PPanel, PShape, PStep};

/// The theme's tokens: how far a finger goes across before a move is a
/// swipe, and down or up before it is a pull. A theme without them has
/// neither.
pub const SWIPE: &str = "swipe.least";
pub const PULL: &str = "page.pull";
/// How many times as fast a page goes out as it came in.
pub const FAST: &str = "page.fast";

/// The page on top as the stage last laid it, and how pages move.
#[derive(Debug, Clone, Default)]
pub struct PPaging {
    /// Where the page on top stands, and the step its view was last told.
    panel: Option<PPanel>,
    told: Option<PStep>,
    depth: usize,
    /// How much of its way the page on top has still to come, and from
    /// where; the page going out, where it stood and how far out it is.
    out: f32,
    from: PFrom,
    gone: Option<(String, PPanel, f32)>,
    /// Where each crumb stands, and how many pages a press on it keeps.
    crumb: Vec<(PRect, usize)>,
    /// Where the finger went down, for a swipe or a pull.
    down: Option<PPoint>,
}

impl PStage {
    /// Lay the page on top in the room under the caption (`under`, which
    /// begins `top` down): in a hand the whole of it, at a desk a square
    /// that Expand makes as large. Its view is given the panel's body,
    /// and told whose record it is when that changed. Nothing while a
    /// hand's bar is drawn out over the space.
    pub(super) fn lay_page(&mut self, under: PSize, top: f32, lying: bool, lively: bool) {
        let theme = std::rc::Rc::clone(&self.theme);
        let trail = self.window.trail().clone();
        let step = trail.top().cloned().filter(|_| !(self.frame.hand && self.window.drawer()));
        let shape = |hand: bool| match hand {
            true => PShape::Whole,
            false => PShape::Page,
        };
        // A page whose table says `bare` is a screen of its own (`pui/path.rs`): all of the window under what the
        // system keeps, the caption's room too, with no head, since its own top row has its way back.
        let bare = step.as_ref().is_some_and(|step| self.modal.find(&step.page).is_some_and(|modal| modal.bare));
        let whole = PSize { width: self.size.width, height: (self.size.height - self.inset).max(0.0) };
        let panel = step.as_ref().map(|_| match bare {
            true => PPanel::of(whole, PShape::Whole, true, lying, theme.as_ref()).bared(true).lower(self.inset),
            false => PPanel::of(under, shape(lying), trail.wide() && !lying, lying, theme.as_ref()).paged(lying).lower(top),
        });
        // Another page on top: deeper, it comes in from where its table
        // says; shallower, the one that was on top goes out the way it
        // came, and the one under it is simply there.
        if step != self.paging.told && lively {
            let deeper = trail.step().len() > self.paging.depth;
            let was = self.paging.told.clone().zip(self.paging.panel);
            (self.paging.out, self.paging.gone) = match deeper {
                true => (1.0, None),
                false => (0.0, was.map(|(step, panel)| (step.page, panel, 0.0))),
            };
            self.paging.from = step.as_ref().map(|step| self.from(&step.page)).unwrap_or_default();
        }
        if let Some(step) = step.as_ref().filter(|step| Some(*step) != self.paging.told.as_ref()) {
            self.content.iter_mut().filter(|(name, _)| *name == step.page).for_each(|(_, view)| _ = view.visit(&step.id));
        }
        (self.paging.told, self.paging.depth, self.paging.panel) = (step.clone(), trail.step().len(), panel);
        let Some((step, panel)) = step.zip(panel) else {
            self.paging.crumb.clear();
            return;
        };
        self.content.iter_mut().filter(|(name, _)| *name == step.page).for_each(|(_, view)| view.set_frame(panel.body));
        // The crumbs, one under another over the page's body: the space,
        // then every page, the one on top last.
        let row = theme.size("text.line").unwrap_or_default() + theme.size("gap").unwrap_or_default();
        let count = match trail.crumbs() {
            true => trail.step().len() + 1,
            false => 0,
        };
        self.paging.crumb = (0..count).map(|keep| (PRect::new(panel.body.origin.x, panel.body.origin.y + keep as f32 * row, panel.body.size.width, row), keep)).collect();
    }

    /// Where a page comes in from: the word after `page` in its table.
    fn from(&self, page: &str) -> PFrom {
        self.modal.find(page).map(|modal| modal.from).unwrap_or_default()
    }

    /// What the window shows now, for the caption's middle: what the
    /// first part shown names (a room), else the space's name.
    pub fn title(&self) -> String {
        let named = self.slot.iter().find_map(|slot| self.view(&slot.part)?.title());
        named.or_else(|| self.window.current().map(|space| space.label().to_string())).unwrap_or_default()
    }

    /// Do a deed as a press on the window's furniture would: a phone's
    /// own Back is `PDeed::Back`. `true` when it changed something.
    pub fn deed(&mut self, deed: &PDeed) -> bool {
        let done = !self.held_back(deed) && self.act(deed);
        self.grant();
        done
    }

    /// Whether the page on top is one a person cannot go back from: the
    /// lowest of the trail, and a `must` of the app's table, as a
    /// welcome is that nothing is to be done before. The app itself can
    /// take it off still (what its parts wish for).
    fn rooted(&self) -> bool {
        let trail = self.window.trail();
        trail.step().len() == 1 && trail.top().is_some_and(|step| self.modal.find(&step.page).is_some_and(|modal| modal.must))
    }

    /// Whether a deed of the person's is one such a page does not allow:
    /// the way back, and out to the space.
    fn held_back(&self, deed: &PDeed) -> bool {
        self.rooted() && matches!(deed, PDeed::Back | PDeed::Jump(0))
    }

    /// Where the page on top stands, while one is open.
    pub fn page_panel(&self) -> Option<PPanel> {
        self.paging.panel
    }

    /// Where each crumb stands while they are shown: the space first,
    /// then every page, the one on top last.
    pub fn crumb(&self) -> Vec<PRect> {
        self.paging.crumb.iter().map(|(rect, _)| *rect).collect()
    }

    /// The page on top, as laid: its name and its panel.
    pub(super) fn page(&self) -> Option<(String, PPanel)> {
        self.paging.told.as_ref().map(|step| step.page.clone()).zip(self.paging.panel)
    }

    /// Whether a page covers the body, all of it come in, so what is
    /// under it need not be drawn at all.
    pub(super) fn covered(&self) -> bool {
        let whole = |panel: PPanel| panel.rect.contains(self.frame.body.center()) && panel.rect.size.width >= self.frame.body.size.width;
        self.paging.panel.is_some_and(whole) && self.paging.out <= 0.0 && self.paging.gone.is_none()
    }

    /// A frame passes: the page on top comes on in, and the one going
    /// goes on out, `step` of their ways (the share of a slide's time
    /// since the last frame). `true` while either moves.
    pub(super) fn page_tick(&mut self, step: f32) -> bool {
        let fast = self.theme.size(FAST).unwrap_or(1.0).max(1.0);
        let moving = self.paging.out > 0.0 || self.paging.gone.is_some();
        self.paging.out = (self.paging.out - step).max(0.0);
        self.paging.gone = self.paging.gone.take().map(|(name, panel, out)| (name, panel, out + step * fast)).filter(|(.., out)| *out < 1.0);
        moving
    }

    /// How far a page that far out of its way is moved, coming in from
    /// (or going out to) where it does: across the window from its edge,
    /// or out of the middle a little way up. It slows as it arrives.
    fn slid(&self, panel: PPanel, out: f32, from: PFrom) -> PPoint {
        let left = out.clamp(0.0, 1.0).powi(2);
        match from {
            PFrom::Centre => PPoint::new(0.0, panel.rect.size.height * 0.12 * left),
            other => PPoint::new(panel.whole.size.width * other.way() * left, 0.0),
        }
    }

    /// Draw the page going out and the page on top, each where it is on
    /// its way, and over the page on top its crumbs while they are shown.
    pub(super) fn draw_page(&self, paint: &mut dyn PPaint) {
        let title = |name: &str| {
            let step = self.paging.told.as_ref().filter(|step| step.page == name && !step.label.is_empty());
            step.map(|step| step.label.clone()).unwrap_or_else(|| self.modal.find(name).map_or(name, PModal::label).to_string())
        };
        let gone = self.paging.gone.as_ref().map(|(name, panel, out)| (name.clone(), *panel, *out, PFrom::Right));
        let open = self.page().map(|(name, panel)| (name, panel, self.paging.out, self.paging.from));
        for (name, panel, out, from) in gone.into_iter().chain(open) {
            let by = self.slid(panel, out, from);
            panel.moved(by).shown(&title(&name), 1.0 - out, paint);
            self.view(&name).into_iter().for_each(|view| show(view, paint, by));
        }
        let Some((_, panel)) = self.page().filter(|_| !self.paging.crumb.is_empty()) else { return };
        // The crumbs lie on a ground of their own over the page's body.
        let (gap, ink, dim) = (paint.size("gap"), paint.color("text.ink"), paint.color("text.dim"));
        let last = self.paging.crumb.last().map_or(panel.body, |(rect, _)| *rect);
        let room = PRect::new(panel.body.origin.x, panel.body.origin.y, panel.body.size.width, last.origin.y + last.size.height - panel.body.origin.y);
        label(paint, room, gap / 2.0, PLight::Rest, true, "");
        let root = self.window.current().map(|space| space.label().to_string()).unwrap_or_default();
        let steps: Vec<String> = std::iter::once(root).chain(self.window.trail().step().iter().map(|step| step.label.clone())).collect();
        let on = steps.len().saturating_sub(1);
        for ((rect, keep), said) in self.paging.crumb.iter().zip(&steps) {
            let row = rect.inset(gap / 4.0);
            let (light, color) = match *keep == on {
                true => (PLight::Strong, ink),
                false => (PLight::Soft, dim),
            };
            label(paint, row, row.size.height / 2.0, light, false, "");
            // Each step a level further in, as the way it was taken.
            let indent = gap * (*keep as f32).min(4.0) / 2.0;
            paint.text(PPoint::new(row.origin.x + gap + indent, row.origin.y + (row.size.height - paint.size("text.line")) / 2.0), said, color);
        }
    }

    /// What can be pressed on the page on top: its view's places, its
    /// head's buttons and its crumbs.
    pub(super) fn page_hand(&self) -> Option<Vec<PRect>> {
        let (name, panel) = self.page()?;
        let own = [panel.back, panel.expand, panel.close].into_iter().filter(|rect| rect.size.width > 0.0);
        let crumb = self.paging.crumb.iter().map(|(rect, _)| *rect);
        let view = self.view(&name).map(|view| view.hand()).unwrap_or_default();
        Some(own.chain(crumb).chain(view).collect())
    }

    /// Send an event to the page on top, while one is open and no modal
    /// is: a press on its head's buttons or a crumb does its deed, one
    /// beside a square goes back to the space; Escape puts the crumbs
    /// away, else goes back; the rest is the page's view's. `None` where
    /// there is no page, or for a press on the caption, which is the
    /// window's own still.
    pub(super) fn page_send(&mut self, event: &PEvent) -> Option<bool> {
        let (name, panel) = self.page().filter(|_| self.window.modal().is_none())?;
        // A bare page lies over the caption too: a press there is its own.
        if !panel.bare && event.at().is_some_and(|at| self.frame.caption.contains(at)) {
            return None;
        }
        let crumb = |at: PPoint| self.paging.crumb.iter().find(|(rect, _)| rect.contains(at)).map(|(_, keep)| *keep);
        let deed = match *event {
            PEvent::KeyDown(PEvent::ESCAPE) => Some(match self.window.trail().crumbs() {
                true => PDeed::Crumbs,
                false => PDeed::Back,
            }),
            PEvent::PointerDown(at) => crumb(at).map(PDeed::Jump).or_else(|| panel.deed(at)).or_else(|| (self.window.trail().crumbs() && !panel.head().contains(at)).then_some(PDeed::Crumbs)),
            _ => None,
        };
        // A page a person cannot go back from keeps Escape for itself.
        if let Some(deed) = deed.filter(|deed| !self.held_back(deed)) {
            return Some(self.act(&deed));
        }
        if let PEvent::PointerDown(_) = event {
            self.focus = Some(name.clone());
        }
        Some(self.give(&name, event))
    }

    /// Keep where a finger goes down; where it is let go, whether it
    /// swiped across or pulled down or up, and do what that does. `Some`
    /// only when it did something. A drag a part holds is the part's.
    pub(super) fn gesture(&mut self, event: &PEvent) -> Option<bool> {
        let at = match *event {
            PEvent::PointerDown(at) => {
                self.paging.down = Some(at);
                return None;
            }
            PEvent::PointerUp(at) => at,
            _ => return None,
        };
        let from = self.paging.down.take().filter(|_| self.holder.is_none())?;
        let (across, down) = (at.x - from.x, at.y - from.y);
        let least = |token: &str| self.theme.size(token).unwrap_or(f32::INFINITY);
        let swipe = across.abs() >= least(SWIPE) && across.abs() > down.abs() * 2.0;
        let pull = down.abs() >= least(PULL) && down.abs() > across.abs() * 2.0;
        // A sheet's head pulled up or down; a page's head pulled down.
        let sheet = self.panel.filter(|panel| panel.grab.size.width > 0.0 && panel.head().contains(from));
        let page = self.page().filter(|(_, panel)| self.window.modal().is_none() && panel.rect.contains(from));
        let deed = match (pull, sheet, &page, down < 0.0) {
            (true, Some(_), _, true) => Some(PDeed::Expand).filter(|_| !self.window.wide()),
            (true, Some(_), _, false) => Some(match self.window.wide() {
                true => PDeed::Expand,
                false => PDeed::Close,
            }),
            (true, None, Some((_, panel)), false) if panel.head().contains(from) => Some(PDeed::Crumbs).filter(|_| !self.window.trail().crumbs()),
            _ => None,
        };
        if let Some(deed) = deed {
            return Some(self.act(&deed));
        }
        if !swipe {
            return None;
        }
        // On to the next as the finger goes left, back as it goes right.
        let way = match across < 0.0 {
            true => 1,
            false => -1,
        };
        let under = match (self.window.modal(), &page) {
            (Some(modal), _) => Some(modal.to_string()),
            (None, Some((name, _))) => Some(name.clone()),
            (None, None) => self.slot.iter().rev().find(|slot| slot.rect.contains(from)).map(|slot| slot.part.clone()),
        };
        let taken = under.as_ref().is_some_and(|name| self.content.iter_mut().any(|(known, view)| *known == *name && view.swipe(way)));
        match (taken, page.is_some() && self.window.modal().is_none(), way) {
            (true, ..) => Some(true),
            (false, true, -1) if !self.held_back(&PDeed::Back) => Some(self.act(&PDeed::Back)),
            _ => None,
        }
    }
}
