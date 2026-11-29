//! Where the tiles of a call stand, and how high the call is. A row of
//! tiles folds where the next does not fit. A tile in focus stands
//! alone, as wide as the call, and the others in rows under it at a
//! share of their size (`call.strip`). The call takes no more of the
//! stream's height than the theme allows: where its tiles would need
//! more, all of them are made smaller, a step at a time, so what stands
//! under them, the pills and what the call says, is never cut. A menu
//! that is open has the room it needs.

use appkit::pui::block::PItem;
use appkit::pui::core::{PPoint, PRect};

use super::{Calling, FACE, HIGH, LOW, SCENE, SHARE, Shown, Tile, WIDE};
use crate::part::present::BAR;
use crate::part::{GAP, LINE};

/// The theme's tokens: the share of its size a tile keeps at each step
/// smaller, and the least share it is made.
pub const LESS: &str = "call.less";
pub const LEAST: &str = "call.least";
/// How wide the room for a name under a tile is at least: a face made
/// small still has its person's name under it.
pub const NAME: &str = "call.name";
/// The share of their size the tiles under one in focus keep, and how
/// large a face in focus is.
pub const STRIP: &str = "call.strip";
pub const BIG: &str = "call.face.big";

impl Calling {
    /// How wide and how high a tile's picture is where the part is that
    /// wide, at that share of its full size, and how high the lines
    /// under it are. In focus, a picture is as wide as the part.
    fn size(&self, tile: &Tile, width: f32, share: f32, big: bool) -> (f32, f32, f32) {
        let size = |token: &str| self.desk.size(token);
        let under = [&tile.name, &tile.said].iter().filter(|said| !said.is_empty()).count() as f32 * size(LINE);
        let wide = |token: &str| match big {
            true => (width * share).min(width),
            false => (size(token) * share).min(width),
        };
        match (&tile.shown, tile.scene, big) {
            (Shown::Face(..), _, true) => ((size(BIG) * share).min(width), (size(BIG) * share).min(width), under),
            (Shown::Face(..), _, false) => (wide(FACE), wide(FACE), under),
            (Shown::Film(_), true, _) => (wide(SCENE), wide(SCENE) * size(LOW), under),
            (Shown::Film(_), false, _) => (wide(WIDE), wide(WIDE) * size(HIGH), under),
        }
    }

    /// Where each tile of a row stands from a height down, a row
    /// folding where the next does not fit; and where they end.
    fn lay_row(&self, tile: &[Tile], inside: f32, share: f32, big: bool, top: f32) -> (Vec<PRect>, f32) {
        let gap = self.desk.size(GAP);
        let (mut at, mut row, mut rect) = (PPoint::new(gap, top), 0.0f32, Vec::new());
        for one in tile {
            let (wide, high, under) = self.size(one, inside, share, big);
            // The picture stands in the middle of the room its name has.
            let room = wide.max(self.desk.size(NAME).min(inside));
            if at.x > gap && at.x + room > gap + inside {
                at = PPoint::new(gap, at.y + row + gap);
                row = 0.0;
            }
            rect.push(PRect::new(at.x + (room - wide) / 2.0, at.y, wide, high));
            at.x += room + gap;
            row = row.max(high + under);
        }
        (rect, at.y + row)
    }

    /// Where each tile's picture stands in a part that wide, from its
    /// own top left; and how high they are together. With one in focus
    /// it is first, alone, and the rest are smaller under it. Where
    /// none is shown there is a line, to say so.
    pub fn lay(&self, tile: &[Tile], width: f32, share: f32) -> (Vec<PRect>, f32) {
        let gap = self.desk.size(GAP);
        let inside = (width - gap * 2.0).max(0.0);
        let (rect, high) = match (self.watch.borrow().focused(tile), tile.split_first()) {
            (true, Some((first, rest))) => {
                let (mut rect, top) = self.lay_row(std::slice::from_ref(first), inside, share, true, 0.0);
                let (more, end) = self.lay_row(rest, inside, share * self.desk.size(STRIP), false, top + gap);
                rect.extend(more);
                (rect, end.max(top))
            }
            _ => self.lay_row(tile, inside, share, false, 0.0),
        };
        (rect, high.max(self.desk.size(LINE) * tile.is_empty() as u8 as f32))
    }

    /// How high a menu stands: its rows and the room round them.
    fn menu_high(&self, row: &[PItem]) -> f32 {
        let (line, gap) = (self.desk.size(LINE), self.desk.size(GAP));
        let one = |item: &PItem| (line + gap / 2.0) * (1.0 + matches!(item, PItem::Level(..)) as u8 as f32);
        row.iter().map(one).sum::<f32>() + gap / 2.0
    }

    /// How high the call is with its tiles at that share of their size:
    /// the head, the tiles, the bar, the pills and what is said.
    fn whole(&self, tile: &[Tile], width: f32, share: f32) -> f32 {
        let (gap, line) = (self.desk.size(GAP), self.desk.size(LINE));
        let (_, tiles) = self.lay(tile, width - gap, share);
        gap + line + gap / 2.0 + tiles + gap + self.desk.size(BAR) + gap / 2.0 + (line + gap + gap / 2.0) * self.row.get().max(1.0) + line * self.line.get().max(1.0) + gap
    }

    /// How high the call stands in a room that wide, with that much
    /// height to share: nothing when this window is in no call. The
    /// share of their size the tiles are drawn at is kept for the draw.
    pub fn high(&self, width: f32, room: f32) -> f32 {
        let every = self.tile();
        // A voice room has no tiles: who is in it is the room itself.
        if every.is_empty() || self.desk.voice() {
            return 0.0;
        }
        let tile = self.watch.borrow().view(every.clone());
        let most = room * self.desk.size(SHARE);
        let (less, least) = (self.desk.size(LESS).clamp(0.1, 0.99), self.desk.size(LEAST));
        let mut share = 1.0;
        while self.whole(&tile, width, share) > most && share * less >= least {
            share *= less;
        }
        self.share.set(share);
        // An open menu stands over the call's head and tiles: where they
        // are lower than it, the call is made higher.
        let menu = self.open(&every).map_or(0.0, |row| self.menu_high(&row.into_iter().map(|(item, _)| item).collect::<Vec<_>>()));
        let (gap, line) = (self.desk.size(GAP), self.desk.size(LINE));
        let above = gap + line + gap / 2.0 + self.lay(&tile, width - gap, share).1;
        (self.whole(&tile, width, share).min(most) + (menu + gap - above).max(0.0)).min(room)
    }
}
