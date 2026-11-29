//! An edge between two columns that the pointer drags: the column at one
//! side of it grows or shrinks, no narrower and no wider than the theme
//! says, and keeps the width it was let go at. A view keeps one for each
//! of its edges, asks it where the edge is to be pressed (`grip`, the
//! window's resize cursor there), and hands it the press, the moves and
//! the let-go; the stage brings it the moves and the let-go wherever the
//! pointer goes while it holds them (`PView::holds`).

use super::super::core::{PPoint, PRect};

/// The theme's token for how wide the strip an edge is pressed and
/// dragged by is.
pub const GRIP: &str = "split.grip";

/// Which side of the edge the column that it sizes stands on: its width
/// is measured from that side of the place.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum PSide {
    #[default]
    Start,
    End,
}

/// An edge, and the press that holds it.
#[derive(Debug, Clone, Copy, PartialEq, Default)]
pub struct PSplit {
    pub side: PSide,
    /// The width the column has, while it is held the one the drag gives.
    pub width: f32,
    /// How far from the edge it was pressed, while it is held.
    held: Option<f32>,
}

impl PSplit {
    pub fn new(side: PSide, width: f32) -> PSplit {
        PSplit { side, width, held: None }
    }

    /// Where the edge stands across `place`, at the width it has.
    pub fn at(&self, place: PRect) -> f32 {
        match self.side {
            PSide::Start => place.origin.x + self.width,
            PSide::End => place.origin.x + place.size.width - self.width,
        }
    }

    /// Where the edge is pressed and dragged from: a strip `grip` wide on
    /// it, as high as the place.
    pub fn grip(&self, place: PRect, grip: f32) -> PRect {
        PRect::new(self.at(place) - grip / 2.0, place.origin.y, grip, place.size.height)
    }

    /// A press: on the grip it holds the edge. `true` when it did.
    pub fn press(&mut self, at: PPoint, place: PRect, grip: f32) -> bool {
        let on = self.grip(place, grip).contains(at);
        if on {
            self.held = Some(at.x - self.at(place));
        }
        on
    }

    /// A move while it is held: the width the edge now gives the column,
    /// between `least` and `most`. Nothing when it is not held.
    pub fn drag(&mut self, at: PPoint, place: PRect, least: f32, most: f32) -> Option<f32> {
        let from = self.held?;
        let x = at.x - from;
        let width = match self.side {
            PSide::Start => x - place.origin.x,
            PSide::End => place.origin.x + place.size.width - x,
        };
        self.width = width.clamp(least, most.max(least));
        Some(self.width)
    }

    /// Let go: the width it was let go at, where it was held.
    pub fn lift(&mut self) -> Option<f32> {
        self.held.take().map(|_| self.width)
    }

    /// Whether it is held.
    pub fn holds(&self) -> bool {
        self.held.is_some()
    }
}
