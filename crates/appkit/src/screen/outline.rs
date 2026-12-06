//! An outline a theme writes as an svg writes a path, built for a gpui
//! window: `M` and `L` to a point, `Q` a curve by one control point, `A`
//! an arc, `Z` back to where it began, all in a box of a hundred units
//! that is stretched to the rectangle it fills. What a sheet's
//! `PMark::Outline` names is filled as this in place of a rounded
//! rectangle (`play.rs`): the beak of an account's mark is one.

use gpui::{Path, PathBuilder, Pixels, point, px};

use crate::pui::core::PRect;

/// The side of the box an outline is written in.
const BOX: f32 = 100.0;

/// The outline, stretched to a rectangle. Nothing for one that is not
/// written as a path is.
pub fn outline(word: &str, rect: &PRect) -> Option<Path<Pixels>> {
    let (wide, high) = (rect.size.width / BOX, rect.size.height / BOX);
    let at = |x: f32, y: f32| point(px(rect.origin.x + x * wide), px(rect.origin.y + y * high));
    // Each letter begins a step; the numbers after it are the step's.
    let mut step: Vec<(char, String)> = Vec::new();
    for sign in word.chars() {
        match (sign.is_ascii_alphabetic(), step.last_mut()) {
            (true, _) => step.push((sign, String::new())),
            (false, Some((_, number))) => number.push(sign),
            (false, None) => {}
        }
    }
    let mut builder = PathBuilder::fill();
    for (letter, number) in step {
        let number: Vec<f32> = number.split([' ', ',']).filter_map(|one| one.parse().ok()).collect();
        match (letter, number.as_slice()) {
            ('M', [x, y]) => builder.move_to(at(*x, *y)),
            ('L', [x, y]) => builder.line_to(at(*x, *y)),
            ('Q', [by_x, by_y, x, y]) => builder.curve_to(at(*x, *y), at(*by_x, *by_y)),
            ('A', [across, down, turn, large, sweep, x, y]) => builder.arc_to(point(px(across * wide), px(down * high)), px(*turn), *large > 0.0, *sweep > 0.0, at(*x, *y)),
            ('Z', []) => builder.close(),
            _ => return None,
        }
    }
    builder.build().ok()
}
