//! The caption: the row at the window's very top, where a system puts
//! its title bar. It carries the app's own mark over the activity bar,
//! on a ground as large as the ground of every icon of the bar under
//! it, and the app's name while a menu stands beside the bar. The mark
//! is also the pin: while the pointer is over it, it shows the pin, and
//! a press on it puts the bar's menu away and brings it back. It is
//! puikit's shell (`src/components/navigation/AppShell/Brand.tsx`): the
//! header's first cell, exactly as wide as the sidebar under it.
//!
//! In a hand (`PFrame::hand`) the caption is the web's bar on a phone
//! (puikit `AppShell`): at its left the one button that draws the bar
//! out, in the app's own shape where its table names one (`hand`), then
//! the app's name; at its right the user. No mark stands beside the
//! button: the button is the app's mark there (the user, 6 December
//! 2026: "the menu must be the Phiogy icon, not two").
//!
//! Where the window has no bar of the system's (`bare`), the caption is
//! what the window is moved by, and its right end carries the window's
//! three buttons. A theme that gives the caption no height has none, and
//! the mark and the pin are the activity bar's own.

use super::activity::{share, square};
use super::menu::{INK, LIT, ROUND, ROW};
use super::{GAP, ICON, INK as TEXT, PActivity, ROW as LINE};
use crate::pui::core::letter::draw_letter;
use crate::pui::core::light::label;
use crate::pui::core::{PLight, PPaint, PPoint, PRect, PSize};
use crate::pui::window::{PDeed, PFrame, PWindow};
use crate::theme::PTheme;

/// The theme's token for how high the caption is.
pub const HIGH: &str = "caption.height";
/// The theme's token for how much of its ground the app's mark fills,
/// a share of the ground's side; a theme without it has the mark as
/// large as an icon.
pub const MARK: &str = "caption.mark";
/// The pin's two icons, puikit's: a pill in a rounded square, wide while
/// the menu is shown.
pub const OPEN: &str = "pin-open";
pub const SHUT: &str = "pin-shut";
/// The icon of the button that draws a hand's bar out.
pub const DRAW: &str = "menu";

/// What a place on the caption is to the system's window: where it is
/// moved by, and its three buttons.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PGrip {
    Drag,
    Min,
    Max,
    Close,
}

impl PGrip {
    /// The window's buttons, from its right end, each with its icon.
    const KNOB: [(PGrip, &'static str); 3] = [(PGrip::Close, "x"), (PGrip::Max, "square"), (PGrip::Min, "minus")];
}

/// The caption of a window.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct PCaption {
    /// Whether the window has no bar of the system's, so that the
    /// caption is what moves it and carries its buttons.
    pub bare: bool,
    /// Whether the pointer is over the mark, which then shows the pin.
    pub over: bool,
    /// Whether the window stands on its welcome, behind a door the
    /// person has not come through (a `must` modal: the sign-in, where
    /// they stand with the house). The caption then carries the menu
    /// alone; the mark and the app's name come once the menu is opened,
    /// as they do on the web.
    pub gated: bool,
}

/// Where everything on the caption is.
struct Plan {
    mark: PRect,
    /// Where the app's name starts, while a menu stands beside the bar.
    name: Option<f32>,
    knob: Vec<(PRect, PGrip)>,
    /// In a hand: the button that draws the bar out, and the user.
    draw: Option<PRect>,
    user: Option<PRect>,
}

impl PCaption {
    /// How high a theme has the caption: nothing in one without it.
    pub fn high(theme: &dyn PTheme) -> f32 {
        theme.size(HIGH).unwrap_or_default()
    }

    /// Where everything is. The mark is over the bar: as wide as the bar
    /// where it stands, a square where it lies. The buttons are squares
    /// from the right end.
    fn plan(&self, frame: &PFrame, theme: &dyn PTheme) -> Plan {
        let (row, bar, menu) = (frame.caption, frame.activity, frame.menu);
        let (top, high) = (row.origin.y, row.size.height);
        let lying = bar.size.width > bar.size.height;
        let wide = match lying {
            true => high,
            false => bar.size.width,
        };
        let mark = PRect::new(bar.origin.x, top, wide, high);
        let beside = !lying && menu.size.width > 0.0;
        let right = row.origin.x + row.size.width;
        let knob: Vec<(PRect, PGrip)> = PGrip::KNOB.iter().enumerate().map(|(nth, (grip, _))| (PRect::new(right - (nth + 1) as f32 * high, top, high, high), *grip)).filter(|_| self.bare).collect();
        let gap = theme.size(GAP).unwrap_or_default();
        match frame.hand {
            // In a hand: the button and the name from the left; the user
            // at the right, before the window's buttons. No mark.
            true => {
                let draw = PRect::new(row.origin.x, top, high, high);
                let user = PRect::new(right - (knob.len() + 1) as f32 * high, top, high, high);
                Plan { mark: PRect::default(), name: Some(draw.origin.x + high + gap / 4.0), knob, draw: Some(draw), user: Some(user) }
            }
            false => Plan { mark, name: beside.then(|| menu.origin.x + gap), knob, draw: None, user: None },
        }
    }

    /// What the pin does: at a desk it puts the bar's menu away and
    /// brings it back, in a hand it draws it out and puts it away.
    fn pin(frame: &PFrame) -> PDeed {
        match frame.hand || frame.activity.size.width > frame.activity.size.height {
            true => PDeed::Side,
            false => PDeed::Fold,
        }
    }

    /// Whether the mark is the pin: it is while a row of the bar has a
    /// menu to put away.
    fn pinned(activity: &PActivity) -> bool {
        activity.item.iter().any(|item| !item.group.is_empty())
    }

    /// Where the mark is, in a caption that has one: nothing otherwise.
    pub fn mark(&self, frame: &PFrame, activity: &PActivity, theme: &dyn PTheme) -> PRect {
        match frame.caption.size.height > 0.0 && !activity.is_empty() {
            true => self.plan(frame, theme).mark,
            false => PRect::default(),
        }
    }

    /// Where a press does something, and what: the mark, which does
    /// what the pin does while a row of the bar has a menu, and
    /// otherwise what the app's data has it do. An app with no bar has
    /// none.
    pub fn spot(&self, frame: &PFrame, activity: &PActivity, theme: &dyn PTheme) -> Vec<(PRect, PDeed)> {
        let pin = PCaption::pin(frame);
        let deed = match PCaption::pinned(activity) {
            true => pin,
            false => activity.home.clone().unwrap_or(pin),
        };
        let mark = self.mark(frame, activity, theme);
        let plan = self.plan(frame, theme);
        let lead = plan.draw.filter(|_| !activity.is_empty()).map(|draw| (draw, PDeed::Side));
        let user = plan.user.zip(activity.user.as_ref().and_then(|user| user.deed.clone()));
        Some((mark, deed)).filter(|_| mark.size.width > 0.0).into_iter().chain(lead).chain(user).collect()
    }

    /// What the system's window is told of the caption, where it is
    /// bare: its buttons, and between everything that is pressed, where
    /// it is moved by.
    pub fn grip(&self, frame: &PFrame, activity: &PActivity, theme: &dyn PTheme) -> Vec<(PRect, PGrip)> {
        let (row, mut out) = (frame.caption, self.plan(frame, theme).knob);
        let mut taken: Vec<PRect> = self.spot(frame, activity, theme).into_iter().map(|(rect, _)| rect).chain(out.iter().map(|(rect, _)| *rect)).collect();
        taken.sort_by(|one, other| one.origin.x.total_cmp(&other.origin.x));
        taken.push(PRect::new(row.origin.x + row.size.width, row.origin.y, 0.0, 0.0));
        let mut left = row.origin.x;
        for rect in taken.iter().filter(|_| self.bare) {
            let free = PRect::new(left, row.origin.y, rect.origin.x - left, row.size.height);
            out.extend((free.size.width > 0.0).then_some((free, PGrip::Drag)));
            left = left.max(rect.origin.x + rect.size.width);
        }
        out
    }

    /// Draw what is shown in the caption's middle: its start is the
    /// app's (the mark or the button, the name), its end the person's,
    /// and its middle what the window shows now, centred on the whole
    /// row and kept clear of both ends (the user, 6 December 2026: "we
    /// always do 3 areas and the centre is missing"), on a ground of its
    /// own. Another room or person, and the top changes with it. Only in
    /// a hand: at a desk the page's own title heads it.
    pub fn centre(&self, frame: &PFrame, activity: &PActivity, window: &PWindow, title: &str, paint: &mut dyn PPaint) {
        let row = frame.caption;
        if !frame.hand || row.size.height <= 0.0 || title.is_empty() || activity.is_empty() {
            return;
        }
        let plan = self.plan(frame, paint.theme());
        let (line, gap, text, round) = (paint.size(LINE), paint.size(GAP), paint.color(TEXT), paint.size(ROUND));
        let name = match activity.logo.label.is_empty() {
            true => window.title.as_str(),
            false => activity.logo.label.as_str(),
        };
        // Where the start ends and the end begins.
        let start = plan.name.map_or(plan.mark.origin.x + plan.mark.size.width, |at| at + paint.measure(name));
        let end = plan.user.iter().chain(plan.knob.iter().map(|(rect, _)| rect)).map(|rect| rect.origin.x).fold(row.origin.x + row.size.width, f32::min);
        let room = (end - start - gap * 2.0).max(0.0);
        let said = crate::pui::block::PText::fit(title, room, &*paint);
        let wide = paint.measure(&said);
        if wide <= 0.0 {
            return;
        }
        let size = |wide: f32| Some(PSize { width: wide.max(0.0), height: line });
        let [_, middle, _] = crate::pui::layout::places(row, crate::pui::layout::PRun::Across, [size(start - row.origin.x), size(wide), size(row.origin.x + row.size.width - end)], gap);
        let Some(middle) = middle else { return };
        let chip = (paint.size(ROW) - gap / 4.0).min(row.size.height);
        let ground = PRect::new(middle.origin.x - gap / 2.0, row.center().y - chip / 2.0, wide + gap, chip);
        label(paint, ground, round, PLight::Soft, false, "");
        paint.text(middle.origin, &said, text);
    }

    /// Draw the caption: the mark on a ground as the bar's icons are,
    /// the pin in its place while the pointer is over it, the name, and
    /// the window's buttons. An app with no bar has its name alone.
    pub fn draw(&self, frame: &PFrame, activity: &PActivity, window: &PWindow, paint: &mut dyn PPaint) {
        let plan = self.plan(frame, paint.theme());
        if frame.caption.size.height <= 0.0 {
            return;
        }
        let (ink, text) = (paint.color(INK), paint.color(TEXT));
        let (icon, round, line, gap) = (paint.size(ICON), paint.size(ROUND), paint.size(LINE), paint.size(GAP));
        // As high as the caption at most (in a hand there is no mark).
        let chip = (paint.size(ROW) - gap / 4.0).min(frame.caption.size.height);
        let name = match activity.logo.label.is_empty() {
            true => window.title.as_str(),
            false => activity.logo.label.as_str(),
        };
        // The row's middle, down; across, the mark's (in a hand there is none).
        let middle = PPoint::new(plan.mark.center().x, frame.caption.center().y);
        let lying = frame.activity.size.width > frame.activity.size.height;
        // The pin shows which way a press goes: wide while a menu is shown.
        let pin = match activity.shown(window, lying) {
            Some(_) => OPEN,
            None => SHUT,
        };
        let over = self.over && PCaption::pinned(activity);
        let ground = square(plan.mark, chip);
        // On the welcome, behind a door not yet come through: the menu
        // alone, and the mark and the name once a menu is opened.
        let shut = self.gated && activity.shown(window, lying).is_none();
        match (activity.is_empty() || shut, over, activity.logo.icon.is_empty()) {
            (true, ..) if shut => {}
            // In a hand there is no mark: the button is the app's mark.
            (false, ..) if frame.hand => {}
            (true, ..) => paint.text(PPoint::new(frame.caption.origin.x + gap, middle.y - line / 2.0), name, text),
            (false, true, _) => {
                label(paint, ground, round, PLight::Strong, false, LIT);
                paint.icon(pin, square(plan.mark, icon), ink);
            }
            (false, false, false) => {
                // The app's mark fills the share of its ground the
                // theme says; it is an icon's size without a word.
                let mark = share(paint, MARK, chip, icon);
                label(paint, ground, round, PLight::Soft, false, "");
                paint.icon(&activity.logo.icon, square(plan.mark, mark), ink);
            }
            (false, false, true) => {
                // A letter stands as an icon does, on no ground of its own.
                label(paint, ground, round, PLight::Soft, false, "");
                { let mark = square(plan.mark, share(paint, MARK, chip, icon)); draw_letter(paint, name, mark, ink) };
            }
        }
        for at in plan.name.into_iter().filter(|_| !activity.is_empty() && !shut) {
            paint.text(PPoint::new(at, middle.y - line / 2.0), name, text);
        }
        // In a hand, the button on a ground as the mark's, lit while the
        // bar is drawn out; and the user as the bar draws them.
        for draw in plan.draw.into_iter().filter(|_| !activity.is_empty()) {
            let light = match window.drawer() {
                true => PLight::Strong,
                false => PLight::Soft,
            };
            label(paint, square(draw, chip), round, light, false, "");
            let (picture, side) = match activity.draw.as_deref() {
                // The app's own shape is a mark: as large as the mark is.
                Some(own) => (own, share(paint, MARK, chip, icon)),
                None => (DRAW, icon),
            };
            paint.icon(picture, square(draw, side), ink);
        }
        for (user, at) in activity.user.iter().zip(plan.user) {
            let side = user.face.as_ref().map_or(chip, |_| share(paint, super::activity::FACE, chip, icon * 7.0 / 5.0));
            super::person(user.face.as_ref(), &user.entry.label, square(at, side), paint);
        }
        for ((rect, _), (_, picture)) in plan.knob.iter().zip(PGrip::KNOB) {
            paint.icon(picture, square(*rect, icon * 4.0 / 5.0), ink);
        }
    }
}
