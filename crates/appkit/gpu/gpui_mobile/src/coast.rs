//! A pan let go while moving coasts on (a fling): the wheel keeps
//! turning the way the finger went, slower each frame, as a phone's
//! lists do, until it is slow enough to stop. How fast it starts is how
//! fast the finger went over its last moves before it lifted; held still
//! before it lifted, it does not coast at all.

use std::collections::VecDeque;
use std::time::{Duration, Instant};

use gpui::{Pixels, Point, px};

/// How far back a lifted finger's moves tell how fast it went.
pub(crate) const RECENT: Duration = Duration::from_millis(100);
/// How much of its speed a coasting pan keeps after a second.
const KEEP: f32 = 0.06;
/// A speed in points a second under which a pan does not coast, or stops.
const LEAST: f32 = 60.0;

/// Where a finger was lately, and when.
pub(crate) type Trail = VecDeque<(Instant, Point<Pixels>)>;

/// A pan coasting: where it turns the wheel, how fast, since when.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Coast {
    pub at: Point<Pixels>,
    speed: Point<f32>,
    last: Instant,
}

fn fast(speed: Point<f32>) -> bool {
    (speed.x * speed.x + speed.y * speed.y).sqrt() >= LEAST
}

impl Coast {
    /// The coast of a finger lifted at `now` after that trail, turning
    /// the wheel at `at`; none if it was too slow.
    pub fn of(trail: &Trail, at: Point<Pixels>, now: Instant) -> Option<Coast> {
        let recent: Vec<&(Instant, Point<Pixels>)> = trail.iter().filter(|(when, _)| now.duration_since(*when) <= RECENT).collect();
        let speed = match (recent.first(), recent.last()) {
            (Some((first, from)), Some((_, to))) if recent.len() > 1 => {
                let span = now.duration_since(*first).as_secs_f32().max(0.001);
                Point { x: (to.x - from.x).as_f32() / span, y: (to.y - from.y).as_f32() / span }
            }
            _ => Point::default(),
        };
        fast(speed).then_some(Coast { at, speed, last: now })
    }

    /// How far it went since it was last asked, and the coast after;
    /// none after, when it is slow enough to stop.
    pub fn step(self, now: Instant) -> (Point<Pixels>, Option<Coast>) {
        let keep = KEEP.powf(now.duration_since(self.last).as_secs_f32());
        // The speed kept, summed over the time: (keep - 1) / ln KEEP.
        let went = (keep - 1.0) / KEEP.ln();
        let by = Point { x: px(self.speed.x * went), y: px(self.speed.y * went) };
        let speed = Point { x: self.speed.x * keep, y: self.speed.y * keep };
        (by, fast(speed).then_some(Coast { speed, last: now, ..self }))
    }
}
