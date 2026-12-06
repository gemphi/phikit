//! Light: the one way a surface is lit, in every app. It is puikit's
//! (`src/tokens/tokens.scss`): one light, three strengths of it, and two
//! ways of laying it.
//!
//! * The surface: light at the foot fading to nothing at the head, so a
//!   heading at the top of a surface stands free. A card, a field, a
//!   panel and a user's mark all wear it.
//! * The label: light from the left, gone before the right; mirrored for
//!   what sits at the right, such as a person's own side of a chat. A
//!   button, a row that is chosen, a pill and a turn wear it. A bar at
//!   the window's side wears it toward the page (`edge`), so that what
//!   stands on the bar runs against it.
//!
//! Nothing here has a colour of its own: a look changes every surface at
//! once by changing the light. A theme that names no light is a flat
//! one, and what is drawn is filled with the token it is given instead.

use super::{PColor, PGlass, PPaint, PRect};
use crate::theme::PTheme;

/// The theme's tokens for the light: its colour, how much of it the
/// strongest shade is, and the share of that a shade at rest and a soft
/// one have.
pub const LIGHT: &str = "shade.light";
pub const SHARE: &str = "shade.share";
pub const REST: &str = "shade.rest";
pub const SOFT: &str = "shade.soft";
/// How many times the share what is chosen or on is lit (1 where a
/// theme does not say).
pub const STRONG: &str = "shade.strong";
/// Where the light fades to, in degrees: 0 is up, 90 to the right, 180
/// down, 270 to the left. A content ground (a card, a row, a label) runs
/// side to side only, whatever the look says (`side`); the window's own
/// panes, set apart from the content, take the surface's turn as it is.
pub const SURFACE: &str = "surface.turn";
pub const LABEL: &str = "label.turn";

/// Which way a content ground's light runs: to the left where the turn
/// is nearer the left, to the right otherwise; never up or down (the
/// user, 25 November 2026: grounds from the foot up belong to set-apart
/// places only, the content runs left to right and back).
pub fn side(turn: f32) -> f32 {
    match (turn.rem_euclid(360.0) - 270.0).abs() < 45.0 {
        true => 270.0,
        false => 90.0,
    }
}
/// What a pane that is not glass stands on, and the ink on anything lit.
pub const GROUND: &str = "window.fill";
pub const INK: &str = "text.ink";
/// Whether a look lays a sweep under the whole window (more than none),
/// and its colours, from the window's left edge to its right (puikit's
/// Jingle: one sweep of the look's own colours, the kit's plain light
/// on everything over it).
pub const SWEEP: &str = "window.sweep";
pub const SWEPT: [&str; 3] = ["window.from", "window.mid", "window.to"];

/// The one-shade glows a look lays over its ground, each its own colour
/// fading to nothing: `window.glow` and `window.glow2`, with a `.share`
/// (how much of the colour shows at the most) and a `.turn` (the way it
/// fades, as `SURFACE`) each. A glow is one shade to nothing, never two
/// colours in one gradient (the user, 6 December 2026); a look names one
/// from each far corner where it wants two, as the muse look's tints are.
pub const GLOW: [&str; 2] = ["window.glow", "window.glow2"];

/// The window's ground: the look's sweep where it lays one, else its one
/// colour (`window.fill`); then any one-shade glows it names, over it.
pub fn ground(paint: &mut dyn PPaint, rect: PRect) {
    let swept = paint.size(SWEEP) > 0.0;
    let colours: Vec<PColor> = SWEPT.iter().filter(|_| swept).filter_map(|token| paint.theme().color(token)).collect();
    match colours.len() {
        0 | 1 => {
            let fill = paint.color(GROUND);
            paint.fill(rect, fill);
        }
        _ => paint.sweep(rect, &colours),
    }
    GLOW.iter().for_each(|name| glow(paint, rect, name));
}

/// One glow over the ground: the look's colour at the share it names (its
/// own alpha where it names none), fading to nothing along its turn. A
/// look without the colour lays none.
fn glow(paint: &mut dyn PPaint, rect: PRect, name: &str) {
    // A clear colour is no glow: a theme names its glows clear, and a look
    // gives one its colour.
    if let Some(color) = paint.theme().color(name).filter(|color| color.a > 0.0) {
        let share = paint.theme().size(&format!("{name}.share")).unwrap_or(color.a);
        let turn = paint.theme().size(&format!("{name}.turn")).unwrap_or(135.0);
        paint.blend(rect, 0.0, PColor { a: share, ..color }, PColor { a: 0.0, ..color }, turn);
    }
}

/// How strong a light is: the faintest for what is at rest, the
/// strongest for what was chosen or is pressed.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PLight {
    Soft,
    Rest,
    Strong,
}

impl PLight {
    /// The shade: the theme's light at this strength. `None` in a theme
    /// that names no light.
    pub fn shade(self, theme: &dyn PTheme) -> Option<PColor> {
        let light = theme.color(LIGHT)?;
        let part = match self {
            // What is chosen or on: a look may give it more than the
            // whole share (`shade.strong`), so it reads where the light is faint.
            PLight::Strong => theme.size(STRONG).unwrap_or(1.0),
            PLight::Rest => theme.size(REST).unwrap_or(1.0),
            PLight::Soft => theme.size(SOFT).unwrap_or(1.0),
        };
        Some(PColor { a: light.a * theme.size(SHARE).unwrap_or(1.0) * part, ..light })
    }
}

/// Fill with the colour of a token, as a flat theme does. A token that
/// is empty draws nothing.
fn flat(paint: &mut dyn PPaint, rect: PRect, radius: f32, token: &str) {
    if !token.is_empty() {
        let color = paint.color(token);
        paint.round(rect, radius, color);
    }
}

/// The surface: light at one side, nothing at the other, side to side.
pub fn surface(paint: &mut dyn PPaint, rect: PRect, radius: f32, light: PLight, token: &str) {
    let turn = side(paint.size(SURFACE));
    lay(paint, rect, radius, light, token, turn);
}

/// A ground lit along a turn: the light at its start, nothing at its end.
fn lay(paint: &mut dyn PPaint, rect: PRect, radius: f32, light: PLight, token: &str, turn: f32) {
    match light.shade(paint.theme()) {
        Some(shade) => paint.blend(rect, radius, shade, PColor { a: 0.0, ..shade }, turn),
        None => flat(paint, rect, radius, token),
    }
}

/// The theme's token for how much of a label's width its light
/// reaches: 0.7 has it gone seven tenths of the way across. A theme
/// without it has the light reach the far side.
pub const REACH: &str = "shade.reach";

/// The label: light from the left, gone at the right, or sooner where
/// the theme says how far it reaches. With `end` it runs the other way;
/// where the look turns the light to the left, every label is mirrored.
pub fn label(paint: &mut dyn PPaint, rect: PRect, radius: f32, light: PLight, end: bool, token: &str) {
    let shade = light.shade(paint.theme());
    lay_label(paint, rect, radius, shade, end, token);
}

/// The theme's tokens for a light that takes the colour of a picture
/// (`label_toned`): how much stronger than the theme's own light it is,
/// and how much of the hue shows at the most. A theme without them has
/// it as strong as the light, and no most.
pub const TONE: &str = "tone.share";
pub const TONE_MOST: &str = "tone.most";

/// The label, its light the colour of a picture (`PPaint::tone`): its
/// hue, pure, as strong as the theme says a toned light is. The light
/// is white, the lightest there is, so the hue is never lighter than
/// that much of the light would be: a dark ground stays dark. A
/// picture with no hue (grey), or none, lights it as the label does.
pub fn label_toned(paint: &mut dyn PPaint, rect: PRect, radius: f32, light: PLight, end: bool, tone: Option<PColor>) {
    let (share, most) = (paint.theme().size(TONE).unwrap_or(1.0), paint.theme().size(TONE_MOST).unwrap_or(1.0));
    let hue = tone.and_then(|tone| {
        let (high, low) = (tone.r.max(tone.g).max(tone.b), tone.r.min(tone.g).min(tone.b));
        let pure = |part: f32| (part - low) / (high - low);
        (high - low > f32::EPSILON).then(|| PColor::new(pure(tone.r), pure(tone.g), pure(tone.b), 1.0))
    });
    let shade = light.shade(paint.theme()).map(|shade| match hue {
        Some(hue) => PColor { a: (shade.a * share).min(most), ..hue },
        None => shade,
    });
    lay_label(paint, rect, radius, shade, end, "");
}

/// A label lit with that shade.
fn lay_label(paint: &mut dyn PPaint, rect: PRect, radius: f32, shade: Option<PColor>, end: bool, token: &str) {
    let reach = paint.theme().size(REACH).unwrap_or(1.0).clamp(0.0, 1.0);
    let wide = rect.size.width * reach;
    let back = side(paint.theme().size(LABEL).unwrap_or(90.0)) == 270.0;
    match (shade, end != back) {
        (Some(shade), false) => paint.blend(PRect::new(rect.origin.x, rect.origin.y, wide, rect.size.height), radius, shade, PColor { a: 0.0, ..shade }, 90.0),
        (Some(shade), true) => {
            paint.blend(PRect::new(rect.origin.x + rect.size.width - wide, rect.origin.y, wide, rect.size.height), radius, PColor { a: 0.0, ..shade }, shade, 90.0)
        }
        (None, _) => flat(paint, rect, radius, token),
    }
}

/// A pane: a piece of the window's own furniture, a bar or a panel that
/// floats. Where the theme has glass it is glass, and what is behind it
/// shows through blurred; where it has none it stands on the window's
/// ground. Either way it wears the surface's light.
pub fn pane(paint: &mut dyn PPaint, rect: PRect, radius: f32, token: &str) {
    match PLight::Rest.shade(paint.theme()) {
        Some(_) => {
            under(paint, rect, radius);
            // A pane is set apart from the content: its light may run up or down.
            let turn = paint.size(SURFACE);
            lay(paint, rect, radius, PLight::Rest, token, turn);
        }
        None => flat(paint, rect, radius, token),
    }
}

/// A pane that stands at an edge of the window, as a bar at its side
/// does: it disappears toward that edge and is lit toward the page.
/// What is pressed inside it runs the other way, so the two lights cross
/// and nothing is filled from edge to edge. `end` is for one at the
/// right edge.
pub fn edge(paint: &mut dyn PPaint, rect: PRect, radius: f32, end: bool, token: &str) {
    match PLight::Rest.shade(paint.theme()) {
        Some(_) => {
            under(paint, rect, radius);
            label(paint, rect, radius, PLight::Rest, !end, token);
        }
        None => flat(paint, rect, radius, token),
    }
}

/// A bar and the column it opens: one pane, one shape with the bar's
/// corners, and two lights woven: the bar's from nothing at its left to
/// its light at its right, the column, its child, against it, from its
/// light at its left to nothing at its right. Where they meet they are
/// square. What stands in the column is lit against the column, and so
/// on down.
pub fn bond(paint: &mut dyn PPaint, first: PRect, second: PRect, radius: f32, token: &str) {
    let whole = PRect::new(first.origin.x, first.origin.y, first.size.width + second.size.width, first.size.height.max(second.size.height));
    match PLight::Rest.shade(paint.theme()) {
        Some(_) => {
            under(paint, whole, radius);
            label(paint, first, 0.0, PLight::Rest, true, token);
            label(paint, second, 0.0, PLight::Rest, false, token);
        }
        None => flat(paint, whole, radius, token),
    }
}

/// What a pane has under its light: glass where the theme has glass, the
/// window's ground where it has none.
fn under(paint: &mut dyn PPaint, rect: PRect, radius: f32) {
    match PGlass::of(paint.theme()) {
        Some(_) => paint.glass(rect, radius),
        None => flat(paint, rect, radius, GROUND),
    }
}

/// The ink on something lit: the theme's own ink, since light has no
/// colour to set another against. In a flat theme, the token's.
pub fn ink(paint: &dyn PPaint, token: &str) -> PColor {
    match paint.theme().color(LIGHT) {
        Some(_) => paint.color(INK),
        None => paint.color(token),
    }
}
