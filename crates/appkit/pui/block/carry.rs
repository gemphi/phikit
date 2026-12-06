//! What a message carries besides its pictures, as the web's room has it
//! (puikit's `RoomShot.tsx`, `Carry`): a video stands as a picture does,
//! its poster covering the message's picture frame (the surface's light
//! where it has none) with the play mark over its middle on a round
//! ground of its own; any other file is a card: its mark on a tile, its
//! name and how big it is, the download mark at its end. Each says where
//! it stands, so the page that holds it knows where a press plays or
//! keeps it.

use super::super::core::light::label;
use super::super::core::{PFit, PLight, PPaint, PPoint, PRect};
use super::say::{HIGH, WIDE};
use super::{DIM, GAP, ICON, INK, LINE, PLead, PText, RADIUS};

/// The house's marks a carried file is drawn with.
pub const PLAY: &str = "play";
pub const FILE: &str = "file";
pub const DOWN: &str = "download";

/// One file a message carries, besides its pictures.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum PCarry<'a> {
    /// A video: its poster's key (empty where it has none).
    Film { poster: &'a str },
    /// Any other file: its name, and how big it is in words.
    File { name: &'a str, size: &'a str },
}

impl PCarry<'_> {
    /// Draw it with its left and top at `at`, no wider than `wide`: where
    /// it stands.
    pub fn draw(&self, paint: &mut dyn PPaint, at: PPoint, wide: f32) -> PRect {
        let (gap, line, icon, corner) = (paint.size(GAP), paint.size(LINE), paint.size(ICON), paint.size(RADIUS));
        let (ink, dim, across) = (paint.color(INK), paint.color(DIM), paint.size(WIDE).min(wide));
        match *self {
            PCarry::Film { poster } => {
                let rect = PRect::new(at.x, at.y, across, paint.size(HIGH));
                match poster.is_empty() {
                    true => label(paint, rect, corner, PLight::Soft, false, ""),
                    false => paint.picture(poster, rect, corner, PFit::Cover),
                }
                let seat = icon + gap;
                let mark = PRect::new(rect.center().x - seat / 2.0, rect.center().y - seat / 2.0, seat, seat);
                label(paint, mark, seat / 2.0, PLight::Rest, false, "");
                paint.icon(PLAY, PRect::new(mark.center().x - icon / 2.0, mark.center().y - icon / 2.0, icon, icon), ink);
                rect
            }
            PCarry::File { name, size } => {
                let high = line * 2.0 + gap;
                let rect = PRect::new(at.x, at.y, across, high);
                label(paint, rect, corner, PLight::Soft, false, "");
                let side = high - gap;
                PLead::Icon(FILE).draw(paint, PRect::new(at.x + gap / 2.0, at.y + gap / 2.0, side, side));
                // The name and the size, between the tile and the download mark.
                let left = at.x + side + gap;
                let room = (across - side - icon - gap * 2.5).max(0.0);
                paint.text(PPoint::new(left, at.y + gap / 2.0), &name.fit(room, paint), ink);
                paint.text(PPoint::new(left, at.y + gap / 2.0 + line), &size.fit(room, paint), dim);
                paint.icon(DOWN, PRect::new(at.x + across - icon - gap / 2.0, rect.center().y - icon / 2.0, icon, icon), dim);
                rect
            }
        }
    }
}
