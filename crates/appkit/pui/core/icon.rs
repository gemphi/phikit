//! An icon: a mark known by its name. It is drawn, takes no events and
//! holds nothing. The painter finds its picture among the app's assets, at
//! `PIcon::path`, and tints it with the theme's colour.
//!
//! Every icon of every app stands on a ground of its own, laid here and
//! nowhere else: one square of the theme's side, wearing the label's
//! light as any other surface does (`core/light.rs`). Because the
//! square is the theme's and not the mark's, icons standing in a row
//! are of one height however their marks are drawn.

use std::collections::HashSet;
use std::sync::OnceLock;

use super::light::{self, PLight};
use super::{PDraw, PPaint, PPoint, PRect, PSize};

/// Every mark the house draws, written from the measures by
/// `script/icon.py`: one name a line.
const MARK: &str = include_str!("../../asset/mark.tsv");

/// The theme's token an icon is tinted with.
pub const INK: &str = "icon.ink";
/// The theme's tokens for the ground: the side of its square and its
/// corner. A theme that names no side lays no ground, and the mark
/// stands alone.
pub const GROUND: &str = "icon.ground";
pub const ROUND: &str = "icon.round";

/// Whether the house draws a mark of this name. An app that keeps its
/// own names for icons asks this before it falls back on anything: a
/// name the house already draws is drawn, and only a name it does not
/// know needs a row in the app's map.
pub fn drawn(name: &str) -> bool {
    static KNOWN: OnceLock<HashSet<&str>> = OnceLock::new();
    let known = KNOWN.get_or_init(|| MARK.lines().map(str::trim).filter(|line| !line.is_empty() && !line.starts_with('#')).collect());
    known.contains(name)
}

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

#[cfg(test)]
mod test {
    //! The roll of marks and the drawings must say the same thing: a
    //! name on the roll with no drawing beside it is a mark an app
    //! would ask for and never see.

    #[test]
    fn every_mark_on_the_roll_is_drawn_and_a_name_that_is_not_on_it_is_not_claimed() {
        let folder = concat!(env!("CARGO_MANIFEST_DIR"), "/asset/icon");
        let name: Vec<&str> = super::MARK.lines().map(str::trim).filter(|line| !line.is_empty() && !line.starts_with('#')).collect();
        assert!(name.len() > 100, "{} marks", name.len());
        let missing: Vec<&&str> = name.iter().filter(|name| !std::path::Path::new(&format!("{folder}/{name}.svg")).is_file()).collect();
        assert!(missing.is_empty(), "on the roll with nothing drawn: {missing:?}");
        assert!(name.iter().all(|name| super::drawn(name)));
        assert!(!super::drawn("no-such-mark") && !super::drawn(""));
    }
}
