//! The panel an open modal is shown in, over a veil, with a title and two
//! buttons: a square in the middle of the window, a drawer at its right
//! edge, or a sheet at its foot, as the modal's shape says. One button
//! makes it as large as the window and what it was again, as any window
//! can be made larger; the other, a press on the veil, or the Escape key
//! closes it.
//!
//! A bare panel has no head: no title and neither button. All of it is
//! its content's, which has its own way out; Escape closes it still.

use super::{PDeed, PShape};
use crate::pui::core::light::{label, pane};
use crate::pui::core::PLight;
use crate::pui::core::{PPaint, PPoint, PRect, PSize};
use crate::theme::PTheme;

/// The theme's tokens for the panel: how much of the window's shorter side
/// the square takes, the veil behind it, its fill, how round it is, and
/// how high its head is.
pub const SHARE: &str = "modal.share";
/// How much of it the square takes in a hand, where a window is small. A
/// theme without it gives a hand the same share as a desk.
pub const HAND: &str = "modal.hand";
/// How much of the window's whole space the square fills, where the theme
/// says: a half makes a square as large as half the window. The share
/// above is then the most of the shorter side it may take.
pub const AREA: &str = "modal.area";
pub const VEIL: &str = "modal.veil";
pub const FILL: &str = "modal.fill";
pub const ROUND: &str = "modal.radius";
pub const HEAD: &str = "modal.head";
/// A colour laid over the panel's glass, where the theme has one: a
/// modal is read over what it floats on, so in a glass look it is less
/// see-through than the window (`modal.tint`, with its own alpha).
pub const TINT: &str = "modal.tint";
/// How far a drawer and a sheet stay from the window's edges, how wide a
/// drawer is, how much of the window's height a sheet takes, and the
/// most a sheet is wide. Neither is ever wider than the window leaves.
pub const MARGIN: &str = "modal.margin";
pub const DRAWER: &str = "drawer.width";
pub const SHEET: &str = "sheet.share";
pub const SPAN: &str = "sheet.width";

/// Where an open modal is, in the window.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct PPanel {
    /// The whole window, which the veil covers.
    pub whole: PRect,
    /// The panel itself.
    pub rect: PRect,
    /// Under its head: where the modal's content goes.
    pub body: PRect,
    /// The two buttons at the right of its head.
    pub expand: PRect,
    pub close: PRect,
    /// A page's way back, at the start of its head; nowhere on a modal.
    pub back: PRect,
    /// A sheet's grab line, in the middle of its head: a press on it, or
    /// a pull up from the head, makes the sheet as large as the window.
    pub grab: PRect,
    /// Whether it is a page of the trail: a press on its title shows the
    /// crumbs, and one beside it goes back to the space.
    pub page: bool,
    /// Whether it is as large as the window.
    pub wide: bool,
    /// Whether it has no head: its body is all of it.
    pub bare: bool,
    /// Whether it is a drawer docked beside the page: no veil, and a
    /// press beside it is the page's.
    pub docked: bool,
}

impl PPanel {
    /// The same panel `by` lower: one laid in the room a caption leaves.
    pub fn lower(self, by: f32) -> PPanel {
        let down = |rect: PRect| rect.moved(PPoint::new(0.0, by));
        PPanel { whole: down(self.whole), rect: down(self.rect), body: down(self.body), expand: down(self.expand), close: down(self.close), back: down(self.back), grab: down(self.grab), ..self }
    }

    /// The same panel docked beside the page, when `docked` and it is
    /// not as large as the window.
    pub fn docked(self, docked: bool) -> PPanel {
        PPanel { docked: docked && !self.wide, ..self }
    }

    /// The same panel with no head, when `bare`: its body is all of it,
    /// and its two buttons are nowhere.
    pub fn bared(self, bare: bool) -> PPanel {
        match bare {
            true => PPanel { body: self.rect, expand: PRect::default(), close: PRect::default(), back: PRect::default(), grab: PRect::default(), bare, ..self },
            false => self,
        }
    }

    /// The panel in a window of that size, in that shape, or the whole
    /// window when `wide`. A square is in the middle, and in a hand takes
    /// the share the theme gives a hand. A drawer stands at the right
    /// edge and a sheet lies at the foot, in the middle of its width,
    /// each a margin clear of the window's edges.
    pub fn of(size: PSize, shape: PShape, wide: bool, hand: bool, theme: &dyn PTheme) -> PPanel {
        let whole = PRect { origin: PPoint::default(), size };
        let share = theme.size(HAND).filter(|_| hand).or(theme.size(SHARE)).unwrap_or(1.0);
        let most = size.width.min(size.height) * share;
        let side = match theme.size(AREA) {
            Some(area) => (size.width * size.height * area).max(0.0).sqrt().min(most),
            None => most,
        };
        let margin = theme.size(MARGIN).unwrap_or_default();
        let (room, high) = ((size.width - margin * 2.0).max(0.0), (size.height - margin * 2.0).max(0.0));
        let across = |token: &str| theme.size(token).unwrap_or(room).min(room);
        // A square never reaches the window's edges: on a phone it keeps the margin, as a drawer and a sheet do.
        let side = side.min(room).min(high);
        let rect = match (wide, shape) {
            (true, _) | (false, PShape::Whole) => whole,
            (false, PShape::Square | PShape::Page) => PRect::new((size.width - side) / 2.0, (size.height - side) / 2.0, side, side),
            (false, PShape::Drawer) => PRect::new(size.width - margin - across(DRAWER), margin, across(DRAWER), high),
            (false, PShape::Sheet) => {
                let tall = (size.height * theme.size(SHEET).unwrap_or(0.5)).min(high);
                PRect::new((size.width - across(SPAN)) / 2.0, size.height - margin - tall, across(SPAN), tall)
            }
        };
        let head = theme.size(HEAD).unwrap_or_default();
        // Its head is a row of three: the title at the start, the buttons
        // at the end (expand, then close), the middle free.
        let bar = PRect::new(rect.origin.x, rect.origin.y, rect.size.width, head);
        let [_, _, tools] = crate::pui::layout::places(bar, crate::pui::layout::PRun::Across, [None, None, Some(PSize { width: head * 2.0, height: head })], 0.0);
        let tools = tools.unwrap_or_default();
        let button = |nth: f32| PRect::new(tools.origin.x + nth * head, tools.origin.y, head, head);
        let body = PRect::new(rect.origin.x, rect.origin.y + head, rect.size.width, rect.size.height - head);
        // A sheet's grab line stands in the middle of its head.
        let [_, grab, _] = crate::pui::layout::places(bar, crate::pui::layout::PRun::Across, [None, Some(PSize { width: head * 2.0, height: head }), None], 0.0);
        let grab = grab.filter(|_| shape == PShape::Sheet).unwrap_or_default();
        let panel = PPanel { whole, rect, body, expand: button(0.0), close: button(1.0), back: PRect::default(), grab, wide, bare: false, docked: false, page: false };
        match shape {
            PShape::Page => panel.paged(hand),
            _ => panel,
        }
    }

    /// The same panel as a page of the trail: the way back at the start
    /// of its head. In a hand a page is as large as it goes already, so
    /// it has no Expand and no close: the way back is the way out.
    pub fn paged(self, hand: bool) -> PPanel {
        let head = self.close.size.height;
        let back = PRect::new(self.rect.origin.x, self.rect.origin.y, head, head);
        match hand {
            true => PPanel { back, expand: PRect::default(), close: PRect::default(), page: true, ..self },
            false => PPanel { back, page: true, ..self },
        }
    }

    /// Its head: the row its title and buttons stand in; nothing for a
    /// bare panel.
    pub fn head(&self) -> PRect {
        let high = match self.bare {
            true => 0.0,
            false => self.body.origin.y - self.rect.origin.y,
        };
        PRect::new(self.rect.origin.x, self.rect.origin.y, self.rect.size.width, high)
    }

    /// What a press at `at` does. `None` for a press on the panel that is
    /// on neither button: it is the content's; and for one beside a
    /// docked panel, which is the page's.
    pub fn deed(&self, at: PPoint) -> Option<PDeed> {
        // A page's way out is to the space; on its head, the title shows the crumbs.
        let (out, title) = match self.page {
            true => (PDeed::Jump(0), Some(PDeed::Crumbs).filter(|_| self.head().contains(at))),
            false => (PDeed::Close, None),
        };
        match (self.close.contains(at), self.expand.contains(at) || self.grab.contains(at), self.back.contains(at), self.rect.contains(at)) {
            (true, ..) => Some(out),
            (false, true, ..) => Some(PDeed::Expand),
            (false, false, true, _) => Some(PDeed::Back),
            (false, false, false, true) => title,
            (false, false, false, false) => (!self.docked).then_some(out),
        }
    }

    /// Whether a point is beside a docked panel: on the page.
    pub fn beside(&self, at: PPoint) -> bool {
        self.docked && !self.rect.contains(at)
    }

    /// The same panel while it slides, `out` of its way still to come
    /// (1 is out of sight, 0 in its place), and how far that moves it:
    /// a drawer along the window's width, from its right edge, and any
    /// other along its height, from its foot. It slows as it arrives.
    pub fn slid(self, out: f32) -> (PPanel, PPoint) {
        let left = out.clamp(0.0, 1.0).powi(2);
        let drawer = self.rect.size.height > self.rect.size.width && self.rect.center().x > self.whole.center().x;
        let by = match drawer {
            true => PPoint::new((self.whole.origin.x + self.whole.size.width - self.rect.origin.x) * left, 0.0),
            false => PPoint::new(0.0, (self.whole.origin.y + self.whole.size.height - self.rect.origin.y) * left),
        };
        (self.moved(by), by)
    }

    /// The same panel moved by that much: a page as it slides.
    pub fn moved(self, by: PPoint) -> PPanel {
        let moved = |rect: PRect| rect.moved(by);
        PPanel { rect: moved(self.rect), body: moved(self.body), expand: moved(self.expand), close: moved(self.close), back: moved(self.back), grab: moved(self.grab), ..self }
    }

    /// Draw the veil, the panel, and its title and its buttons where it
    /// has a head.
    pub fn draw(&self, title: &str, paint: &mut dyn PPaint) {
        self.shown(title, 1.0, paint);
    }

    /// Draw it with its veil only so far there: 1 is all of it.
    pub fn shown(&self, title: &str, there: f32, paint: &mut dyn PPaint) {
        let (veil, ink) = (paint.color(VEIL), paint.color("text.ink"));
        let veil = crate::pui::core::PColor { a: veil.a * there.clamp(0.0, 1.0), ..veil };
        let (gap, line, icon) = (paint.size("gap"), paint.size("text.line"), paint.size("icon.size"));
        let round = match self.wide {
            true => 0.0,
            false => paint.size(ROUND),
        };
        let head = self.close.size.height;
        // A docked panel stands beside the page, which is not veiled.
        if !self.docked {
            paint.fill(self.whole, veil);
        }
        // A panel floats: it is a pane, glass where the theme has glass,
        // and over the glass the theme's tint for a modal, so it reads.
        pane(paint, self.rect, round, FILL);
        // Only a look with glass has a tint for a modal, and only a tint
        // with some colour is laid.
        if crate::pui::core::PGlass::of(paint.theme()).is_some()
            && let Some(tint) = paint.theme().color(TINT).filter(|tint| tint.a > 0.0)
        {
            paint.round(self.rect, round, tint);
        }
        if self.bare {
            return;
        }
        // Its head stands on a ground of its own, against the panel's.
        let bar = PRect::new(self.rect.origin.x, self.rect.origin.y, self.rect.size.width, head);
        label(paint, bar, round, PLight::Soft, true, "");
        // A page's title stands in the middle of its head, the way back
        // at its start: three places. A modal's stands at the start.
        let title = crate::pui::block::PText::fit(title, (self.rect.size.width - head * 4.0).max(0.0), &*paint);
        let wide = paint.measure(&title);
        let middle = crate::pui::layout::places(bar, crate::pui::layout::PRun::Across, [None, Some(PSize { width: wide, height: line }), None], gap)[1];
        let at = match (self.page, middle) {
            (true, Some(middle)) => middle.origin,
            _ => self.rect.origin.plus(PPoint::new(gap, (head - line) / 2.0)),
        };
        paint.text(at, &title, ink);
        // Every button on a ground of its own.
        let shown = |rect: &PRect| rect.size.width > 0.0;
        for (name, rect) in [("arrow-left", self.back), ("maximize", self.expand), ("x", self.close)].into_iter().filter(|(_, rect)| shown(rect)) {
            label(paint, rect.inset(gap / 4.0), (head - gap / 2.0) / 2.0, PLight::Rest, false, "");
            paint.icon(name, rect.inset((head - icon) / 2.0), ink);
        }
        // The grab line: a short pill, lit, in the middle of a sheet's head.
        if shown(&self.grab) {
            let thick = (gap / 3.0).max(3.0);
            let pill = PRect::new(self.grab.center().x - head / 2.0, self.grab.origin.y + gap / 2.0, head, thick);
            label(paint, pill, thick / 2.0, PLight::Strong, false, "");
        }
    }
}
