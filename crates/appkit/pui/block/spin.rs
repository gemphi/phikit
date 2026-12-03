//! A spinner: something is on its way and the person waits for it (a sign-in, a code mailed). Round dots on a ring,
//! each a little larger and brighter than the one before, so they read as a spiral turning once in the theme's time.
//! It stands in the middle of a place on a pane of its own, so what is under it gives way while it turns. Its sizes,
//! how many dots and how long a turn takes are the theme's (`spin.*`); its colour is the ink's. A theme without them
//! draws none.

use std::f32::consts::TAU;
use std::sync::OnceLock;

use super::super::core::light::pane;
use super::super::core::{PPaint, PRect};
use super::{GAP, INK, RADIUS};

/// The theme's tokens: the ring's width, the largest dot's, how many dots, and a turn's time in milliseconds.
const SIZE: &str = "spin.size";
const DOT: &str = "spin.dot";
const COUNT: &str = "spin.count";
const TURN: &str = "spin.turn";

/// When the first spinner was drawn: every spinner turns from it, so one drawn again goes on where it was.
static BEGUN: OnceLock<web_time::Instant> = OnceLock::new();

/// Draw the spinner in the middle of `over`, as far round as the time says. The rectangle it stands in.
pub fn spin(paint: &mut dyn PPaint, over: PRect) -> Option<PRect> {
    let (size, dot, count, turn) = (paint.size(SIZE), paint.size(DOT), paint.size(COUNT) as usize, paint.size(TURN));
    let (gap, radius, ink) = (paint.size(GAP), paint.size(RADIUS), paint.color(INK));
    (size > 0.0 && dot > 0.0 && count > 0 && turn > 0.0).then_some(())?;
    let begun = BEGUN.get_or_init(web_time::Instant::now);
    let round = (begun.elapsed().as_millis() as f32 % turn) / turn;
    let centre = over.center();
    let ground = PRect::new(centre.x - size / 2.0 - gap, centre.y - size / 2.0 - gap, size + gap * 2.0, size + gap * 2.0);
    pane(paint, ground, radius, "");
    let ring = (size - dot) / 2.0;
    (0..count).for_each(|step| {
        let share = (step + 1) as f32 / count as f32;
        let angle = TAU * (round + step as f32 / count as f32);
        let wide = dot * share.sqrt();
        let (x, y) = (centre.x + ring * angle.cos() - wide / 2.0, centre.y + ring * angle.sin() - wide / 2.0);
        let mut colour = ink;
        colour.a *= share;
        paint.round(PRect::new(x, y, wide, wide), wide / 2.0, colour);
    });
    Some(ground)
}
