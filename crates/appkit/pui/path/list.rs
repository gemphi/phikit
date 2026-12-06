//! A question and its options are one region (the user, 6 December
//! 2026): where a list shares its row with other parts, the row is one
//! ground, the other parts stand straight on it, and each record's line
//! is a ground inside it, lit from the other side of the region's light.
//! Same row, same region; a list alone in its row is lines of its own.

use super::lay::{PGround, PLayer, PUnit};
use super::part::GAP;
use super::row::{self, PItem, PShape};
use crate::pui::core::{PPoint, PRect};

impl PLayer<'_> {
    /// One region: what stands over the list, then the list's lines under
    /// it, each `pad` in from the region's sides.
    pub(super) fn group(&self, over: &[PItem], line: Vec<PUnit>, wide: f32, pad: PPoint) -> PUnit {
        let gap = self.paint.size(GAP);
        let mut piece = Vec::new();
        // The parts over the list keep the region's padding above them,
        // and half a gap under them before the first line.
        let head = row::lay(self.paint, PPoint::default(), wide, pad, PShape::of(false, over), over, &mut piece);
        let mut top = head - pad.y + gap / 2.0;
        let mut inner = Vec::new();
        for one in line {
            inner.push((PGround::Within, PRect::new(pad.x, top, wide - pad.x * 2.0, one.high)));
            piece.extend(one.piece.into_iter().map(|piece| piece.moved(PPoint::new(pad.x, top))));
            top += one.high + gap / 2.0;
        }
        PUnit { inner, ..PUnit::of(top - gap / 2.0 + pad.y, piece, Some(PGround::Row)) }
    }
}
