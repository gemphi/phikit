//! A question and its options are one region (the user, 6 December
//! 2026): where a list shares its row with other parts, the row is one
//! ground, the other parts stand straight on it, and each record's line
//! is a ground inside it, lit from the other side of the region's light.
//! Same row, same region; a list alone in its row is lines of its own.

use super::lay::{PGround, PLayer, PUnit, tall};
use super::part::{GAP, NAV, PKind, PPiece, size};
use super::row::{self, PItem, PShape};
use super::table::PThird;
use crate::pui::core::{PPoint, PRect};

/// A record's field for how many wait behind it (`count={notice.count}`):
/// a main place wears it as a small tag over its top end corner, and none
/// where it says nothing.
pub const COUNT: &str = "count";

impl PLayer<'_> {
    /// A text with the words of the records its screen is about in place
    /// of each `{kind.field}`: the record the app says the screen is
    /// about, else the kind's first. A plain `{field}` is left as it is,
    /// for the row's own record.
    pub(super) fn about(&self, text: &str) -> String {
        let (mut out, mut rest) = (String::new(), text);
        while let Some((before, after)) = rest.split_once('{') {
            out.push_str(before);
            let named = after.split_once('}').and_then(|(key, tail)| key.split_once('.').map(|(kind, field)| (kind, field, tail)));
            match named {
                Some((kind, field, tail)) => {
                    let record = self.guide.about(kind).or_else(|| self.record(kind).into_iter().next());
                    out.push_str(record.as_ref().and_then(|record| record.field(field)).unwrap_or_default());
                    rest = tail;
                }
                None => {
                    out.push('{');
                    rest = after;
                }
            }
        }
        out + rest
    }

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
            // What stands in an option runs against the option's ground.
            piece.extend(one.piece.into_iter().map(|piece| PPiece { end: true, ..piece.moved(PPoint::new(pad.x, top)) }));
            top += one.high + gap / 2.0;
        }
        PUnit { inner, ..PUnit::of(top - gap / 2.0 + pad.y, piece, Some(PGround::Row)) }
    }

    /// A record's rows as one region: one row is itself, on the ground
    /// of a list's line; several stand one under another on one ground,
    /// none on a ground of its own (a post: who, the picture, the words,
    /// what to do).
    pub(super) fn region(&self, rows: Vec<PUnit>) -> PUnit {
        let gap = self.paint.size(GAP);
        let high = tall(&rows, gap / 2.0);
        let mut piece = Vec::new();
        let mut top = 0.0;
        for one in rows {
            piece.extend(one.piece.into_iter().map(|piece| piece.moved(PPoint::new(0.0, top))));
            top += one.high + gap / 2.0;
        }
        PUnit::of(high, piece, Some(PGround::Item))
    }

    /// The main places: a kind's records side by side, each as wide as
    /// the others, the one whose screen is shown the one a person is in.
    /// A place whose record counts something (`count`) wears the count
    /// as a small tag over its top end corner, half out of the place,
    /// so the place's own word stays readable under it.
    pub(super) fn places(&self, kind: &str, wide: f32) -> PUnit {
        let (gap, high, all) = (self.paint.size(GAP) / 2.0, self.paint.size(NAV), self.record(kind));
        let each = ((wide - gap * all.len().saturating_sub(1) as f32) / all.len().max(1) as f32).max(0.0);
        let mut piece = Vec::new();
        for (index, one) in all.iter().enumerate() {
            let rect = PRect::new(index as f32 * (each + gap), 0.0, each, high);
            // Straight in the compartment, which is lit from its start.
            piece.push(PPiece { kind: PKind::Nav, rect, line: vec![one.name.clone()], go: one.go.clone(), key: one.name.clone(), side: PThird::Middle, on: one.go == self.base(), faint: false, end: true });
            let count = one.field(COUNT).map(|count| self.about(count)).filter(|count| !count.is_empty());
            piece.extend(count.map(|count| {
                let (tag, line) = size(self.paint, PKind::Tag, &count, each);
                let at = PRect::new(rect.origin.x + each - tag.width / 2.0, -tag.height / 2.0, tag.width, tag.height);
                PPiece { kind: PKind::Tag, rect: at, line, go: one.go.clone(), key: one.name.clone(), side: PThird::Middle, on: false, faint: false, end: true }
            }));
        }
        PUnit::of(high, piece, None)
    }
}
