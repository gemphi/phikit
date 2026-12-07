//! A question and its options are one region (the user, 6 December
//! 2026): where a list shares its row with other parts, the row is one
//! ground, the other parts stand straight on it, and each record's line
//! is a ground inside it, lit from the other side of the region's light.
//! Same row, same region; a list alone in its row is lines of its own.

use super::lay::{PGround, PLayer, PUnit, tall};
use super::part::{GAP, NAV, PKind, PPiece, RINGS, high};
use super::row::{self, PItem, PShape};
use super::table::{PRecord, PThird};
use crate::pui::core::{PPoint, PRect};

/// A record's field for the letter its ring shows, and the one that says
/// a story is seen.
const INITIAL: &str = "initial";
const SEEN: &str = "seen";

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
    pub(super) fn places(&self, kind: &str, wide: f32) -> PUnit {
        let (gap, high, all) = (self.paint.size(GAP) / 2.0, self.paint.size(NAV), self.record(kind));
        let each = ((wide - gap * all.len().saturating_sub(1) as f32) / all.len().max(1) as f32).max(0.0);
        let piece = all.iter().enumerate().map(|(index, one)| PPiece {
            kind: PKind::Nav,
            rect: PRect::new(index as f32 * (each + gap), 0.0, each, high),
            line: vec![one.name.clone()],
            go: one.go.clone(),
            key: one.name.clone(),
            side: PThird::Middle,
            on: one.go == self.base(),
            faint: false,
            // Straight in the compartment, which is lit from its start.
            end: true,
        });
        PUnit::of(high, piece.collect(), None)
    }

    /// A row of story rings: a kind's records left to right, each a ring
    /// with the person's letter, bright where their story is unseen and
    /// faint where it is seen, their name under it. A press opens the
    /// viewer. The first record is the person's own story to add to.
    pub(super) fn rings(&self, kind: &str, wide: f32) -> PUnit {
        let (gap, mark) = (self.paint.size(GAP), self.paint.size(RINGS));
        let name = high(self.paint, PKind::Name);
        let (each, tall) = (mark + gap, mark + gap / 2.0 + name);
        let across = wide.max(mark);
        let letter = |one: &PRecord| one.field(INITIAL).map(str::to_string).unwrap_or_else(|| one.name.chars().next().map(|first| first.to_uppercase().collect()).unwrap_or_default());
        let mut piece = Vec::new();
        for (index, one) in self.record(kind).iter().enumerate() {
            let left = index as f32 * each;
            // No more than fill the row: the rest wait off its end.
            if left + mark > across {
                break;
            }
            let seen = one.field(SEEN).is_some_and(|seen| !seen.is_empty());
            piece.push(PPiece { kind: PKind::Ring, rect: PRect::new(left, 0.0, mark, mark), line: vec![letter(one)], go: one.go.clone(), key: one.name.clone(), side: PThird::Middle, on: !seen, faint: seen, end: true });
            piece.push(PPiece { kind: PKind::Name, rect: PRect::new(left, mark + gap / 2.0, mark, name), line: vec![one.name.clone()], go: String::new(), key: one.name.clone(), side: PThird::Middle, on: false, faint: seen, end: true });
        }
        PUnit::of(tall, piece, None)
    }
}
