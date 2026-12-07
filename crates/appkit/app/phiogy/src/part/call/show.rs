//! One tile of a call as it is drawn: a light around one who is heard;
//! their camera, a screen, or their face; who it is and how they are
//! under it; and at its foot, at the right, what more can be done with
//! it. A screen this window stopped watching is a card instead, saying
//! whose it is, with Watch, which puts it in focus, and beside it the
//! eye that watches it alongside what is.

use appkit::pui::block::{PBand, PFace};
use appkit::pui::core::{PFit, PLight, PPaint, PPoint, PRect, light};

use super::lay::NAME;
use super::watch::{Deed, Menu};
use super::{Calling, Shown, Tile};
use crate::data;
use crate::part::tool::Tool;
use crate::part::{DIM, GAP, INK, LINE, RADIUS, fit};

impl Calling {
    /// The control that opens a menu: its mark on a round ground of its
    /// own, lit while that menu is open.
    pub(super) fn more(&self, paint: &mut dyn PPaint, rect: PRect, menu: Menu) {
        let (deed, open) = self.opens(menu.clone());
        let light = match open {
            true => PLight::Strong,
            false => PLight::Rest,
        };
        light::label(paint, rect, rect.size.width / 2.0, light, false, "");
        let icon = Tool::read(data::ACT).of("more", open, &self.desk.text).map(|(icon, _)| icon.to_string()).unwrap_or_default();
        paint.icon(&icon, rect.inset(rect.size.width / 8.0), paint.color(INK));
        paint.press(rect);
        self.anchor.borrow_mut().push((menu, rect));
        self.spot.borrow_mut().push((rect, deed));
    }

    /// Draw a tile with its picture there; `every` is every tile of the
    /// call, the person a screen is of among them.
    pub(super) fn show(&self, paint: &mut dyn PPaint, one: &Tile, rect: PRect, every: &[Tile]) {
        let (gap, line, radius, icon) = (paint.size(GAP), paint.size(LINE), paint.size(RADIUS), paint.size("icon.size"));
        let (ink, dim) = (paint.color(INK), paint.color(DIM));
        let round = matches!(one.shown, Shown::Face(..));
        // One who is heard has a light around them.
        if one.loud {
            let ring = PRect::new(rect.origin.x - gap / 4.0, rect.origin.y - gap / 4.0, rect.size.width + gap / 2.0, rect.size.height + gap / 2.0);
            light::label(paint, ring, radius.max(ring.size.width / 2.0 * round as u8 as f32), PLight::Strong, false, "");
        }
        match (&one.shown, self.watch.borrow().held(one)) {
            (Shown::Film(_), true) => self.card(paint, one, rect, every),
            (Shown::Film(name), false) => {
                light::label(paint, rect, radius, PLight::Rest, false, "");
                paint.picture(name, rect, radius, PFit::Cover);
            }
            // Their face: the picture they gave, the site's cell, or their letter (`crowd.rs`).
            (Shown::Face(id, name), _) => self.desk.seat(id, name, "").face(paint, rect),
        }
        let under = [(&one.name, ink), (&one.said, dim)];
        for (index, (said, color)) in under.into_iter().filter(|(said, _)| !said.is_empty()).enumerate() {
            let said = fit(said, rect.size.width.max(paint.size(NAME)), paint);
            paint.text(PPoint::new(rect.center().x - paint.measure(&said) / 2.0, rect.origin.y + rect.size.height + index as f32 * line), &said, color);
        }
        // What more can be done with it, at its foot: inside a picture's
        // corner, at the edge of a face's square.
        let size = (icon + gap / 4.0).min(rect.size.width / 2.0);
        let inset = gap / 4.0 * !round as u8 as f32;
        self.more(paint, PRect::new(rect.origin.x + rect.size.width - size - inset, rect.origin.y + rect.size.height - size - inset, size, size), Menu::Tile(one.key.clone()));
    }

    /// A screen not watched: whose it is, Watch, and the eye beside it.
    fn card(&self, paint: &mut dyn PPaint, one: &Tile, rect: PRect, every: &[Tile]) {
        let (gap, line, radius) = (paint.size(GAP), paint.size(LINE), paint.size(RADIUS));
        light::label(paint, rect, radius, PLight::Soft, false, "");
        let whose = every.iter().find(|other| !other.scene && other.far == one.far).map(|other| other.name.clone()).unwrap_or_default();
        let said = fit(&self.desk.text.fill("call.screen.of", "name", &whose), rect.size.width - gap, paint);
        let middle = rect.center();
        paint.text(PPoint::new(middle.x - paint.measure(&said) / 2.0, middle.y - line - gap / 4.0), &said, paint.color(INK));
        let tool = Tool::read(data::ACT);
        let text = &self.desk.text;
        let mut pill = Vec::new();
        pill.extend(tool.of("watch", false, text).map(|(icon, said)| ((icon.to_string(), said.to_string(), true), Deed::Watch(one.key.clone(), true))));
        pill.extend(tool.of("along", false, text).map(|(icon, _)| ((icon.to_string(), String::new(), false), Deed::Watch(one.key.clone(), false))));
        let band: Vec<(&str, &str, bool)> = pill.iter().map(|((icon, said, on), _)| (icon.as_str(), said.as_str(), *on)).collect();
        let span = band.span(paint).min(rect.size.width);
        let drawn = band.draw_in(paint, PPoint::new(middle.x - span / 2.0, middle.y + gap / 4.0), span);
        self.spot.borrow_mut().extend(drawn.into_iter().zip(pill).map(|(rect, (_, deed))| (rect, deed)));
    }
}
