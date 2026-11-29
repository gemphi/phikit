//! The status: at the foot of a room, where the line is and what it
//! holds. On one surface: at the left that the line is open and where,
//! or why it is not; at the right its limits, as the board has them.
//! A copy just kept (appkit's errand `kept`) is said in the line's place
//! for a while (`status.kept` of data/theme.tsv, in seconds): on a phone
//! nothing else shows where it went.

use std::path::Path;
use std::time::{Duration, Instant};

use appkit::pui::core::{PDraw, PLight, PPaint, PPoint, PRect, PView, light};
use appkit::screen::errand::KEPT;

use super::{DIM, Desk, GAP, INK, LINE, RADIUS, fit};
use crate::board::lock;

/// Where the line is.
pub struct Status {
    frame: PRect,
    desk: Desk,
    /// A copy kept: its folder and name, as a person reads them, and when.
    kept: Option<(String, Instant)>,
}

/// How long a kept copy is said, in seconds (data/theme.tsv).
const KEPT_FOR: &str = "status.kept";

impl Status {
    pub fn new(desk: Desk) -> Status {
        Status { frame: PRect::default(), desk, kept: None }
    }

    /// The copy kept, while it is still said.
    fn kept(&self) -> Option<&str> {
        let shown = Duration::from_secs_f32(self.desk.size(KEPT_FOR).max(0.0));
        self.kept.as_ref().filter(|(_, when)| when.elapsed() < shown).map(|(said, _)| said.as_str())
    }

    /// The line's limits, as a person reads them.
    fn limit(&self) -> String {
        let text = &self.desk.text;
        let (caller, watch, beat) = {
            let board = lock(&self.desk.board);
            (board.limit.caller, board.limit.watch, board.limit.beat / 1000)
        };
        let said = [("status.caller", caller as u64), ("status.watch", watch as u64), ("status.beat", beat)];
        let part: Vec<String> = said.iter().map(|(name, count)| text.fill(name, "count", &count.to_string())).collect();
        part.join(&format!(" {} ", text.get("between")))
    }
}

impl PDraw for Status {
    fn draw(&self, paint: &mut dyn PPaint, origin: PPoint) {
        let (gap, line, radius) = (paint.size(GAP), paint.size(LINE), paint.size(RADIUS));
        let (ink, dim) = (paint.color(INK), paint.color(DIM));
        let (start, wide) = self.desk.column(self.frame.size.width);
        let rect = PRect::new(origin.x + start, origin.y + gap / 2.0, wide, (self.frame.size.height - gap).max(0.0));
        light::surface(paint, rect, radius, PLight::Soft, "");
        let text = &self.desk.text;
        let said = match (self.kept(), self.desk.line.as_ref()) {
            (Some(kept), _) => text.fill("status.kept", "at", kept),
            (None, Ok(at)) => text.fill("status.open", "at", at),
            (None, Err(why)) => text.fill("status.shut", "why", why),
        };
        let top = rect.center().y - line / 2.0;
        let inside = wide - gap * 2.0;
        let said = fit(&said, inside, paint);
        paint.text(PPoint::new(rect.origin.x + gap, top), &said, ink);
        // The limits stand at the right when there is room for both.
        let limit = self.limit();
        let room = inside - paint.measure(&said) - gap;
        if paint.measure(&limit) <= room {
            paint.text(PPoint::new(rect.origin.x + gap + inside - paint.measure(&limit), top), &limit, dim);
        }
    }
}

impl PView for Status {
    fn frame(&self) -> PRect {
        self.frame
    }

    fn set_frame(&mut self, frame: PRect) {
        self.frame = frame;
    }

    /// A copy was kept (`kept <path>`): its folder and name are said.
    fn tell(&mut self, word: &str) -> bool {
        let Some(path) = word.strip_prefix(KEPT).and_then(|rest| rest.strip_prefix(' ')) else { return false };
        let path = Path::new(path);
        let named = [path.parent().and_then(Path::file_name), path.file_name()].into_iter().flatten().map(|part| part.to_string_lossy()).collect::<Vec<_>>().join("/");
        self.kept = Some((named, Instant::now()));
        true
    }

    /// While a kept copy is said, every frame is drawn, so it goes when
    /// its time is up.
    fn tick(&mut self) -> bool {
        self.kept.as_ref().is_some_and(|(_, when)| when.elapsed() < Duration::from_secs_f32(self.desk.size(KEPT_FOR).max(0.0) + 1.0))
    }
}
