//! The wait: Phiegg's egg, softened. Something is on its way and the person
//! waits for it (a sign-in, a code mailed, the work drawer asking), and the
//! house waits in its own shape - not in the ring of dots every other
//! program turns, which this drew before and which says nothing of whose
//! program this is.
//!
//! The egg is the `wait` mark (`asset/icon-wait.tsv`), drawn from the
//! measures as every mark of the house is, standing upright in the middle of
//! a place on a pane of its own, so what is under it gives way. It breathes:
//! its ink full, then the theme's rest of it, and full again, once in the
//! theme's time. It breathes rather than running a light round its outline
//! (as the web kit's egg does) because the painter draws a mark whole, and a
//! travelling light would mean writing the egg's geometry a second time in
//! code, when the measures are where it lives. Its sizes and its time are
//! the theme's (`spin.*`); its colour is the ink's. A theme without them
//! draws none.

use std::f32::consts::TAU;
use std::sync::OnceLock;

use super::super::core::light::pane;
use super::super::core::{PPaint, PRect};
use super::{GAP, INK, RADIUS};

/// The theme's tokens: the egg's height, a breath's time in milliseconds,
/// and how much of the ink is left at the breath's lowest.
const SIZE: &str = "spin.size";
const TURN: &str = "spin.turn";
const REST: &str = "spin.rest";

/// When the first wait was drawn: every wait breathes from it, so one drawn
/// again goes on where it was.
static BEGUN: OnceLock<web_time::Instant> = OnceLock::new();

/// Draw the egg in the middle of `over`, as far through its breath as the
/// time says. The rectangle it stands in.
pub fn spin(paint: &mut dyn PPaint, over: PRect) -> Option<PRect> {
    let (size, turn) = (paint.size(SIZE), paint.size(TURN));
    let (gap, radius, mut ink) = (paint.size(GAP), paint.size(RADIUS), paint.color(INK));
    (size > 0.0 && turn > 0.0).then_some(())?;
    let begun = BEGUN.get_or_init(web_time::Instant::now);
    let breath = (begun.elapsed().as_millis() as f32 % turn) / turn;
    let rest = paint.theme().size(REST).unwrap_or(0.4).clamp(0.0, 1.0);
    // A cosine breath: full as it begins and ends, the rest of the ink in
    // the middle, nowhere a jump.
    ink.a *= rest + (1.0 - rest) * ((TAU * breath).cos() + 1.0) / 2.0;
    let centre = over.center();
    let ground = PRect::new(centre.x - size / 2.0 - gap, centre.y - size / 2.0 - gap, size + gap * 2.0, size + gap * 2.0);
    pane(paint, ground, radius, "");
    paint.icon("wait", PRect::new(centre.x - size / 2.0, centre.y - size / 2.0, size, size), ink);
    Some(ground)
}
