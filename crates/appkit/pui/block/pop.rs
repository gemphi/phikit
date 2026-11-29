//! A pop: a card that floats over what is there, beside where it was
//! asked for (a face pressed), never outside its place; it stands on the
//! ground a menu floats on. A press outside it, or Escape, puts it away:
//! the part that shows it says so.

use super::super::core::light::surface;
use super::super::core::{PLight, PPaint, PPoint, PRect, PSize};
use super::RADIUS;

/// The window's own ground, under a float's light, so what is behind it
/// does not show through.
const GROUND: &str = "window.fill";

/// Where a card that size floats for a press at `at`: right of it, else
/// left of it where there is no room at the right; a quarter of it over
/// the press; inside `bound`.
pub fn place(size: PSize, at: PPoint, bound: PRect, gap: f32) -> PRect {
    let right = at.x + gap;
    let x = match right + size.width <= bound.origin.x + bound.size.width {
        true => right,
        false => at.x - gap - size.width,
    };
    let most = |from: f32, room: f32, wide: f32| (from + room - wide).max(from);
    let x = x.clamp(bound.origin.x, most(bound.origin.x, bound.size.width, size.width));
    let y = (at.y - size.height / 4.0).clamp(bound.origin.y, most(bound.origin.y, bound.size.height, size.height));
    PRect::new(x, y, size.width.min(bound.size.width), size.height.min(bound.size.height))
}

/// The ground a float stands on: the window's own, and the surface's
/// light over it.
pub fn ground(paint: &mut dyn PPaint, rect: PRect) {
    let radius = paint.size(RADIUS);
    paint.round(rect, radius, paint.color(GROUND));
    surface(paint, rect, radius, PLight::Rest, "");
}
