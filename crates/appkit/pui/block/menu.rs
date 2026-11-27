//! A menu: what can be done with one thing, open by the control that
//! asked for it, over what is round it. Its rows are words that head
//! what follows, choices (each its icon and its words, the one that is
//! so lit) and levels (its words over a slider of its steps). It stands
//! on a ground of the window's own, so nothing shows through. A form's
//! drop is one (`form/drop.rs`), and so is a call's menu of a person.
//!
//! It only draws and says where each row stands: what a press does is
//! the app's, by the row's place in the list.

use super::{DIM, GAP, ICON, INK, LINE, RADIUS};
use crate::pui::core::light::{label, surface};
use crate::pui::core::{PLight, PPaint, PPoint, PRect, PSize};
use crate::pui::form::PChoice;

/// The theme's token for the window's own ground.
const GROUND: &str = "window.fill";

/// One row of a menu.
#[derive(Debug, Clone, PartialEq)]
pub enum PItem {
    /// Words that head the rows after them, dim; nothing is done with them.
    Head(String),
    /// A choice: its icon (none for nothing), its words, whether it is so.
    Pick(String, String, bool),
    /// A level: its words, the steps of its slider, the value kept now.
    Level(String, Vec<PChoice>, String),
}

/// Where a press on a menu does something: the row's place in the
/// list, and for a level the step under it.
pub type PMenuSpot = (PRect, usize, Option<usize>);

/// A menu's rows. Any list of them is one.
pub trait PMenu {
    fn item(&self) -> &[PItem];

    /// How high a row is: a line and half a gap, a level two.
    fn row_high(&self, paint: &dyn PPaint, item: &PItem) -> f32 {
        let high = paint.size(LINE) + paint.size(GAP) / 2.0;
        match item {
            PItem::Level(..) => high * 2.0,
            PItem::Head(_) | PItem::Pick(..) => high,
        }
    }

    /// How large it stands: as wide as its widest words with an icon
    /// and the room round them, as high as its rows.
    fn size(&self, paint: &dyn PPaint) -> PSize {
        let gap = paint.size(GAP);
        let words = self.item().iter().map(|item| match item {
            PItem::Head(word) | PItem::Pick(_, word, _) | PItem::Level(word, ..) => paint.measure(word),
        });
        let wide = words.fold(0.0, f32::max) + paint.size(ICON) + gap * 1.25;
        let high: f32 = self.item().iter().map(|item| self.row_high(paint, item)).sum();
        PSize { width: wide, height: high + gap / 2.0 }
    }

    /// Where it stands by the control that opened it, inside `bound`:
    /// over it where there is room above, else under it; its left at
    /// the control's left, moved in where it would stand out.
    fn place(&self, paint: &dyn PPaint, at: PRect, bound: PRect) -> PPoint {
        let (size, gap) = (self.size(paint), paint.size(GAP) / 4.0);
        let over = at.origin.y - gap - size.height;
        let top = match over >= bound.origin.y {
            true => over,
            false => (at.origin.y + at.size.height + gap).min(bound.origin.y + bound.size.height - size.height).max(bound.origin.y),
        };
        let most = (bound.origin.x + bound.size.width - size.width).max(bound.origin.x);
        PPoint::new(at.origin.x.clamp(bound.origin.x.min(most), most), top)
    }

    /// Draw it with its top left there: where each choice and each step
    /// of a level can be pressed. A level's slider is the form's own.
    fn draw(&self, paint: &mut dyn PPaint, at: PPoint) -> Vec<PMenuSpot> {
        let size = self.size(paint);
        let (gap, line, icon, radius) = (paint.size(GAP), paint.size(LINE), paint.size(ICON), paint.size(RADIUS));
        let (ink, dim) = (paint.color(INK), paint.color(DIM));
        let ground = PRect { origin: at, size };
        paint.round(ground, radius, paint.color(GROUND));
        surface(paint, ground, radius, PLight::Rest, "");
        let (mut top, mut spot) = (at.y + gap / 4.0, Vec::new());
        for (index, item) in self.item().iter().enumerate() {
            let high = self.row_high(paint, item);
            let row = PRect::new(at.x + gap / 4.0, top, size.width - gap / 2.0, high);
            let left = row.origin.x + gap / 4.0;
            match item {
                PItem::Head(word) => paint.text(PPoint::new(left, row.center().y - line / 2.0), word, dim),
                PItem::Pick(mark, word, so) => {
                    if *so {
                        label(paint, row, radius, PLight::Strong, false, "");
                    }
                    (!mark.is_empty()).then(|| paint.icon(mark, PRect::new(left, row.center().y - icon / 2.0, icon, icon), ink));
                    paint.text(PPoint::new(left + icon + gap / 4.0, row.center().y - line / 2.0), word, ink);
                    paint.press(row);
                    spot.push((row, index, None));
                }
                PItem::Level(word, step, now) => {
                    paint.text(PPoint::new(left, row.origin.y + gap / 4.0), word, ink);
                    let (_, rect) = crate::pui::form::slider(step, now, paint, PPoint::new(left, row.origin.y + high / 2.0), row.size.width - gap / 2.0);
                    rect.iter().for_each(|rect| paint.press(*rect));
                    spot.extend(rect.into_iter().enumerate().map(|(step, rect)| (rect, index, Some(step))));
                }
            }
            top += high;
        }
        spot
    }
}

impl PMenu for [PItem] {
    fn item(&self) -> &[PItem] {
        self
    }
}

impl PMenu for Vec<PItem> {
    fn item(&self) -> &[PItem] {
        self
    }
}
