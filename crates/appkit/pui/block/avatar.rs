//! An avatar: a person's own figure, built from parts they chose (a face
//! shape, a skin tone, hair and its colour, eyes, an outfit), drawn here
//! from the kit's light and the font's round forms - never a picture, so
//! it stands wherever a face does (a chat row, the profile, the builder's
//! stage) at any size, in the one blue world's light.
//!
//! What each part is comes as a spec a page resolves from the person's
//! picks: `avatar face=<shape> tone=<#rgb> crop=<cut> dye=<#rgb>
//! gaze=<eyes> outfit=<cut> wear=<#rgb>`. No colour is the block's own:
//! the skin, hair and outfit colours are the picks', the eyes and mouth
//! the theme's ink. Every fill fades from a colour to less of itself, as
//! a swatch does, so nothing is a flat block.

use super::super::core::{PColor, PPaint, PRect};
use super::INK;

/// How a value says it is an avatar: the word that begins the spec. A
/// value that begins with it is drawn here in place of a picture.
pub const MARK: &str = "avatar";

/// The keys of the spec, one part each.
const FACE: &str = "face";
const TONE: &str = "tone";
const CROP: &str = "crop";
const DYE: &str = "dye";
const GAZE: &str = "gaze";
const OUTFIT: &str = "outfit";
const WEAR: &str = "wear";

/// The light runs side to side, as every ground in this world does.
const TURN: f32 = 90.0;

/// The spec a value holds, where it is an avatar's: the words after
/// `avatar`. Nothing for a value that is a picture or none.
pub fn spec(value: &str) -> Option<&str> {
    let rest = value.strip_prefix(MARK)?;
    match rest.is_empty() || rest.starts_with(char::is_whitespace) {
        true => Some(rest.trim()),
        false => None,
    }
}

/// A colour a pick writes as `#rrggbb`; nothing for one that is none.
fn colour(word: &str) -> Option<PColor> {
    let hex = word.strip_prefix('#').filter(|hex| hex.len() == 6)?;
    let part = |at: usize| u8::from_str_radix(hex.get(at..at + 2)?, 16).ok().map(|part| f32::from(part) / 255.0);
    Some(PColor::new(part(0)?, part(2)?, part(4)?, 1.0))
}

/// A colour brought that far toward another.
fn toward(from: PColor, to: PColor, share: f32) -> PColor {
    let mix = |one: f32, other: f32| one + (other - one) * share;
    PColor::new(mix(from.r, to.r), mix(from.g, to.g), mix(from.b, to.b), 1.0)
}

/// A colour with white, and with black, mixed in: a part's light side and
/// its deep side.
fn lit(colour: PColor) -> PColor {
    toward(colour, PColor::new(1.0, 1.0, 1.0, 1.0), 0.28)
}
fn deep(colour: PColor) -> PColor {
    toward(colour, PColor::new(0.0, 0.0, 0.0, 1.0), 0.28)
}

/// The value of a key in the spec; nothing where it has none.
fn field<'a>(spec: &'a str, key: &str) -> &'a str {
    spec.split_whitespace().find_map(|one| one.strip_prefix(key)?.strip_prefix('=')).unwrap_or_default()
}

/// How wide a head is, how tall, and how round its chin: by the face
/// shape chosen. Round where the shape is none.
fn shape(face: &str) -> (f32, f32, f32) {
    match face {
        "oval" => (0.48, 0.60, 1.0),
        "square" => (0.54, 0.56, 0.42),
        "heart" => (0.55, 0.56, 0.58),
        "long" => (0.44, 0.62, 1.0),
        _ => (0.52, 0.56, 1.0),
    }
}

/// Fill a part of the figure as a colour fading to less of itself, round
/// in its corners by `radius`, its corners taking those shares (as the
/// head's chin is rounder than its jaw).
fn part(paint: &mut dyn PPaint, rect: PRect, radius: f32, corner: [f32; 4], colour: PColor) {
    paint.corner(corner);
    paint.blend(rect, radius, lit(colour), colour, TURN);
    paint.corner([1.0, 1.0, 1.0, 1.0]);
}

/// Draw the avatar the spec says in `rect`: its figure in the largest
/// square the rect holds, head and shoulders, every part on the last.
/// Colours come from the spec; the eyes and mouth from the theme's ink.
pub fn draw(paint: &mut dyn PPaint, rect: PRect, spec: &str) {
    let side = rect.size.width.min(rect.size.height);
    let (ox, oy) = (rect.center().x - side / 2.0, rect.center().y - side / 2.0);
    let box_of = |fx: f32, fy: f32, fw: f32, fh: f32| PRect::new(ox + fx * side, oy + fy * side, fw * side, fh * side);

    let ink = paint.color(INK);
    let skin = colour(field(spec, TONE)).unwrap_or(ink);
    let hair = colour(field(spec, DYE)).unwrap_or_else(|| deep(skin));
    let cloth = colour(field(spec, WEAR)).unwrap_or(ink);
    let (crop, gaze) = (field(spec, CROP), field(spec, GAZE));
    let (wide, tall, chin) = shape(field(spec, FACE));

    // The head's square, by the shape; its top near the figure's top.
    let head = box_of(0.5 - wide / 2.0, 0.16, wide, tall);
    let hr = head.size.width / 2.0;

    // The shoulders, behind all else, in the outfit's colour.
    part(paint, box_of(0.14, 0.82, 0.72, 0.30), side * 0.16, [1.0, 1.0, 0.2, 0.2], cloth);

    // Hair that falls behind the head: the sides of a bob, a long fall to
    // the shoulders. Drawn before the head so the face sits over it.
    let behind = match crop {
        "bob" => Some(0.70),
        "long" => Some(0.86),
        _ => None,
    };
    if let Some(low) = behind {
        let (hx, hw) = (head.origin.x - side * 0.03, head.size.width + side * 0.06);
        part(paint, PRect::new(hx, head.origin.y + side * 0.04, hw, low * side - head.origin.y), side * 0.1, [1.0, 1.0, 0.6, 0.6], hair);
    }

    // The neck, in skin, under the head.
    part(paint, box_of(0.43, 0.70, 0.14, 0.16), side * 0.04, [0.4, 0.4, 0.2, 0.2], skin);

    // The head itself: round at the crown, its chin as the shape says.
    part(paint, head, hr, [1.0, 1.0, chin, chin], skin);

    // The eyes, and the hint of a mouth below them, in the theme's ink.
    let eye_y = head.origin.y + head.size.height * 0.44;
    let eye = side * 0.05;
    for cx in [0.5 - wide * 0.22, 0.5 + wide * 0.22] {
        let at = PRect::new(ox + cx * side - eye / 2.0, eye_y, eye, eye);
        match gaze {
            "calm" => paint.round(PRect::new(at.origin.x, at.origin.y + eye * 0.35, eye, eye * 0.3), eye * 0.15, ink),
            "wide" => {
                paint.round(at.inset(-eye * 0.15), eye * 0.65, toward(ink, skin, 0.7));
                paint.round(at, eye / 2.0, ink);
            }
            _ => paint.round(at, eye / 2.0, ink),
        }
    }
    let mouth = PRect::new(ox + (0.5 - wide * 0.12) * side, head.origin.y + head.size.height * 0.70, wide * 0.24 * side, eye * 0.5);
    paint.round(mouth, eye * 0.25, toward(skin, ink, 0.4));

    // Hair that falls over the head: a cap on the crown, a fringe, and
    // what a cut adds on top (a bun, curls).
    if crop != "bald" {
        let cap = PRect::new(head.origin.x - side * 0.015, head.origin.y - side * 0.02, head.size.width + side * 0.03, head.size.height * 0.42);
        part(paint, cap, hr, [1.0, 1.0, 0.3, 0.3], hair);
        match crop {
            "bun" => part(paint, box_of(0.5 - 0.09, 0.05, 0.18, 0.14), side * 0.09, [1.0, 1.0, 1.0, 1.0], hair),
            "curly" => {
                for fx in [0.5 - wide * 0.4, 0.5, 0.5 + wide * 0.4] {
                    part(paint, PRect::new(ox + fx * side - side * 0.06, head.origin.y - side * 0.05, side * 0.12, side * 0.12), side * 0.06, [1.0, 1.0, 1.0, 1.0], hair);
                }
            }
            _ => {}
        }
    }
}

#[cfg(test)]
mod test {
    use super::super::super::core::{PColor, PRect, PSheet, PMark};
    use crate::theme::PLook;

    fn marks(spec: &str) -> Vec<PMark> {
        let look = PLook::read("color\ttext.ink\t#1d1d1b\n");
        let mut sheet = PSheet::new(&look);
        super::draw(&mut sheet, PRect::new(0.0, 0.0, 100.0, 100.0), spec);
        sheet.mark
    }

    /// The spec is told from a picture by its first word.
    #[test]
    fn a_value_is_an_avatar_only_when_it_begins_with_the_word() {
        assert_eq!(super::spec("avatar tone=#ffffff"), Some("tone=#ffffff"));
        assert_eq!(super::spec("avatar"), Some(""));
        assert_eq!(super::spec("sheet/face.webp"), None);
        assert_eq!(super::spec("avataria"), None);
    }

    /// The skin the pick names is the head's colour: a blend whose deep
    /// side is that very tone stands where the head is.
    #[test]
    fn the_skin_tone_the_pick_names_fills_the_head() {
        let tone = PColor::new(1.0, 0.0, 0.0, 1.0);
        let skinned = marks("face=round tone=#ff0000 crop=short dye=#000000 gaze=open outfit=tee wear=#0000ff");
        assert!(skinned.iter().any(|mark| matches!(mark, PMark::Blend { to, .. } if *to == tone)), "a blend ending in the chosen skin tone");
    }

    /// A bald avatar lays no hair; one with a cut lays more fills than it.
    #[test]
    fn a_cut_lays_more_than_a_bald_head() {
        let bald = marks("face=round tone=#f0d0b0 crop=bald dye=#2a1a0a gaze=open outfit=tee wear=#0000ff");
        let curly = marks("face=round tone=#f0d0b0 crop=curly dye=#2a1a0a gaze=open outfit=tee wear=#0000ff");
        assert!(curly.len() > bald.len(), "a cut draws more than a bald head");
    }
}
