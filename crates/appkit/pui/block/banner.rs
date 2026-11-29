//! A banner: a picture as wide as its place and as high as the theme's
//! shape for banners says (`form.banner`), covering it, with words over
//! its foot on a ground of their own, lit side to side, so they read on
//! any picture: a host's picture with its name, at the top of its list
//! of rooms.

use super::super::core::light::label;
use super::super::core::{PFit, PLight, PPaint, PPoint, PRect};
use super::{GAP, INK, LINE, PText, RADIUS};

/// The theme's token for a banner's shape: how many times as wide as it
/// is high (2: twice as wide).
pub const BANNER: &str = "form.banner";

/// A banner: its picture, by its key, and the words over its foot.
pub trait PBanner {
    fn picture(&self) -> &str;

    fn title(&self) -> &str {
        ""
    }

    /// How high it stands at that width: the theme's shape for banners;
    /// none where it has no picture.
    fn high(&self, paint: &dyn PPaint, wide: f32) -> f32 {
        match self.picture().is_empty() {
            true => 0.0,
            false => wide / paint.theme().size(BANNER).unwrap_or(2.0).max(1.0),
        }
    }

    /// Draw it at the top of a place as wide as `rect`; where it stands.
    fn banner(&self, paint: &mut dyn PPaint, rect: PRect) -> PRect {
        let place = PRect::new(rect.origin.x, rect.origin.y, rect.size.width, self.high(paint, rect.size.width));
        if place.size.height <= 0.0 {
            return place;
        }
        let (gap, line, radius) = (paint.size(GAP), paint.size(LINE), paint.size(RADIUS));
        paint.picture(self.picture(), place, radius, PFit::Cover);
        if !self.title().is_empty() {
            // The words on a label's ground across the foot, lit from the left.
            let foot = PRect::new(place.origin.x, place.origin.y + place.size.height - line - gap, place.size.width, line + gap);
            label(paint, foot, radius, PLight::Strong, false, "");
            let said = self.title().fit(place.size.width - gap * 2.0, paint);
            paint.text(PPoint::new(foot.origin.x + gap, foot.origin.y + gap / 2.0), &said, paint.color(INK));
        }
        place
    }
}

/// A picture's key and its words.
impl PBanner for (&str, &str) {
    fn picture(&self) -> &str {
        self.0
    }

    fn title(&self) -> &str {
        self.1
    }
}
