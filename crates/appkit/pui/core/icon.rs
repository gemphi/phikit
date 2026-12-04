//! An icon: a mark known by its name. It is drawn, takes no events and
//! holds nothing. The painter finds its picture among the app's assets, at
//! `PIcon::path`, and tints it with the theme's colour.
//!
//! Every icon of every app stands on a ground of its own, laid here and
//! nowhere else: one square of the theme's side, wearing the label's
//! light as any other surface does (`core/light.rs`). Because the
//! square is the theme's and not the mark's, icons standing in a row
//! are of one height however their marks are drawn.

use super::light::{self, PLight};
use super::{PDraw, PPaint, PPoint, PRect, PSize};

/// The theme's token an icon is tinted with.
pub const INK: &str = "icon.ink";
/// The theme's tokens for the ground: the side of its square and its
/// corner. A theme that names no side lays no ground, and the mark
/// stands alone.
pub const GROUND: &str = "icon.ground";
pub const ROUND: &str = "icon.round";

/// A mark known by its name.
#[derive(Debug, Clone, PartialEq)]
pub struct PIcon {
    pub name: String,
    pub size: PSize,
}

impl PIcon {
    pub fn new(name: &str, size: PSize) -> PIcon {
        PIcon { name: name.to_string(), size }
    }

    /// Where the icon's picture is among an app's assets.
    pub fn path(&self) -> String {
        format!("icon/{}.svg", self.name)
    }
}

/// The ground an icon stands on, in the middle of where its mark is
/// drawn: the square the theme's side says, never smaller than the mark
/// itself. Nothing where the theme names no side.
pub fn ground(paint: &mut dyn PPaint, over: PRect) {
    let side = paint.size(GROUND);
    if side <= 0.0 {
        return;
    }
    let (side, round) = (side.max(over.size.width).max(over.size.height), paint.size(ROUND));
    let centre = over.center();
    let square = PRect::new(centre.x - side / 2.0, centre.y - side / 2.0, side, side);
    light::label(paint, square, round, PLight::Rest, false, "");
}

impl PDraw for PIcon {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let (ink, rect) = (paint.color(INK), PRect { origin, size: self.size });
        ground(paint, rect);
        paint.icon(&self.name, rect, ink);
    }
}
