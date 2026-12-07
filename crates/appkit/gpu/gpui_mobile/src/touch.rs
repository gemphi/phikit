//! A finger on the glass, as what a desk's pointer does. gpui hands raw
//! touches on but turns none of them into a press, so the phone does it
//! here, the same on Android and iOS:
//!
//! * a finger that lifts where it went down (within the slop) is a tap:
//!   a press and a let-go there, on the lift, so a finger that only
//!   began a drag presses nothing;
//! * a finger that moves further is a pan: the wheel turned by as far as
//!   it moved, at where it went down, so what was under it scrolls with
//!   the finger; let go while moving, it coasts on, slower each frame,
//!   as a phone's lists do (a fling);
//! * a finger held still for `HOLD` is a long press: the right button,
//!   where the app has a menu; its lift presses nothing more;
//! * a second finger makes the two a pinch: gpui's `PinchEvent`, by how
//!   far apart they grow or close, at the middle of the two. What one
//!   finger began ends there, and nothing more is done until both lift;
//! * the last finger off the glass takes the pointer with it: the pointer
//!   leaves the window, as a desk's does, so what lit under it (a
//!   control's name shown over it) goes out instead of staying lit.
//!
//! Time is handed in (`now`), so a desk tries all of it (test/touch.rs);
//! `step` is called each frame for what goes on with no finger moving.

use std::collections::VecDeque;
use std::time::{Duration, Instant};

use gpui::{Modifiers, MouseButton, MouseDownEvent, MouseExitEvent, MouseMoveEvent, MouseUpEvent, PinchEvent, Pixels, PlatformInput, Point, ScrollDelta, ScrollWheelEvent, TouchPhase, px};

use crate::coast::{Coast, RECENT, Trail};

/// How far a finger moves before a tap becomes a pan, in points.
pub const SLOP: Pixels = px(8.);
/// How long a finger holds still before it is a long press.
pub const HOLD: Duration = Duration::from_millis(500);

/// What the system says a finger did.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Phase {
    Down,
    Move,
    Up,
    /// The system took the finger (a call came, a gesture of its own):
    /// what it began is left undone.
    Cancel,
}

#[derive(Clone, Debug)]
struct Finger {
    id: u64,
    start: Point<Pixels>,
    last: Point<Pixels>,
    panning: bool,
    /// When it went down, and whether it was held long enough to press.
    since: Instant,
    held: bool,
    /// Where it was lately, for how fast it went when it lifts.
    trail: Trail,
}

/// Two fingers: each where it is, and how far apart they were last.
#[derive(Clone, Copy, Debug)]
struct Pair {
    one: (u64, Point<Pixels>),
    two: (u64, Point<Pixels>),
    span: f32,
}

/// What the hand on the glass is doing.
#[derive(Clone, Debug, Default)]
enum Hand {
    #[default]
    Off,
    One(Finger),
    Two(Pair),
    /// A pinch ended with a finger still down: nothing until it lifts.
    Spent(u64),
}

/// The fingers followed, and a pan still coasting.
#[derive(Default, Debug)]
pub struct Touch {
    hand: Hand,
    coast: Option<Coast>,
}

fn far(from: Point<Pixels>, to: Point<Pixels>) -> bool {
    apart(from, to) >= SLOP.as_f32()
}

fn apart(from: Point<Pixels>, to: Point<Pixels>) -> f32 {
    let (x, y) = ((to.x - from.x).as_f32(), (to.y - from.y).as_f32());
    (x * x + y * y).sqrt()
}

fn wheel(at: Point<Pixels>, by: Point<Pixels>, phase: TouchPhase) -> PlatformInput {
    PlatformInput::ScrollWheel(ScrollWheelEvent { position: at, delta: ScrollDelta::Pixels(by), modifiers: Modifiers::default(), touch_phase: phase })
}

fn press(at: Point<Pixels>, button: MouseButton) -> Vec<PlatformInput> {
    let modifiers = Modifiers::default();
    vec![
        PlatformInput::MouseDown(MouseDownEvent { button, position: at, modifiers, click_count: 1, first_mouse: false }),
        PlatformInput::MouseUp(MouseUpEvent { button, position: at, modifiers, click_count: 1 }),
    ]
}

/// The pointer leaves the window from where the finger lifted.
fn leave(at: Point<Pixels>) -> PlatformInput {
    PlatformInput::MouseExited(MouseExitEvent { position: at, pressed_button: None, modifiers: Modifiers::default() })
}

fn pinch(pair: &Pair, delta: f32, phase: TouchPhase) -> PlatformInput {
    let middle = Point { x: (pair.one.1.x + pair.two.1.x) / 2.0, y: (pair.one.1.y + pair.two.1.y) / 2.0 };
    PlatformInput::Pinch(PinchEvent { position: middle, delta, modifiers: Modifiers::default(), phase })
}

impl Touch {
    /// Whether a finger is down.
    pub fn down(&self) -> bool {
        !matches!(self.hand, Hand::Off)
    }

    /// Whether a pan is still coasting.
    pub fn coasting(&self) -> bool {
        self.coast.is_some()
    }

    /// What a finger did at `now`, as the pointer's events, in the window's points.
    pub fn feel(&mut self, id: u64, phase: Phase, at: Point<Pixels>, now: Instant) -> Vec<PlatformInput> {
        let was = self.down();
        let hand = std::mem::take(&mut self.hand);
        let (hand, mut said) = match (phase, hand) {
            (Phase::Down, Hand::Off) => {
                // A finger on a coasting list stops it, as on a phone.
                let mut said: Vec<PlatformInput> = self.coast.take().map(|coast| wheel(coast.at, Point::default(), TouchPhase::Ended)).into_iter().collect();
                // The pointer is where the finger is, for what lights under it.
                said.push(PlatformInput::MouseMove(MouseMoveEvent { position: at, pressed_button: None, modifiers: Modifiers::default() }));
                (Hand::One(Finger { id, start: at, last: at, panning: false, since: now, held: false, trail: VecDeque::from([(now, at)]) }), said)
            }
            // A second finger: what the first began ends, and a pinch begins.
            (Phase::Down, Hand::One(finger)) if finger.id != id => {
                let pair = Pair { one: (finger.id, finger.last), two: (id, at), span: apart(finger.last, at) };
                let mut said: Vec<PlatformInput> = finger.panning.then(|| wheel(finger.start, Point::default(), TouchPhase::Ended)).into_iter().collect();
                said.push(pinch(&pair, 0.0, TouchPhase::Started));
                (Hand::Two(pair), said)
            }
            (Phase::Move, Hand::One(finger)) if finger.id == id => {
                let (finger, said) = self.pan(finger, at, now);
                (Hand::One(finger), said)
            }
            (Phase::Move, Hand::Two(pair)) if pair.one.0 == id || pair.two.0 == id => {
                let moved = match pair.one.0 == id {
                    true => Pair { one: (id, at), ..pair },
                    false => Pair { two: (id, at), ..pair },
                };
                let span = apart(moved.one.1, moved.two.1);
                let delta = match pair.span > 0.0 {
                    true => span / pair.span - 1.0,
                    false => 0.0,
                };
                let moved = Pair { span, ..moved };
                (Hand::Two(moved), vec![pinch(&moved, delta, TouchPhase::Moved)])
            }
            // Where it lifts is the pan's last move: a quick flick says much
            // of its way only there.
            (Phase::Up, Hand::One(finger)) if finger.id == id => {
                let (finger, mut said) = self.pan(finger, at, now);
                said.extend(self.lift(finger, now));
                (Hand::Off, said)
            }
            (Phase::Cancel, Hand::One(finger)) if finger.id == id => (Hand::Off, finger.panning.then(|| wheel(finger.start, Point::default(), TouchPhase::Cancelled)).into_iter().collect()),
            (Phase::Up | Phase::Cancel, Hand::Two(pair)) if pair.one.0 == id || pair.two.0 == id => {
                let left = match pair.one.0 == id {
                    true => pair.two.0,
                    false => pair.one.0,
                };
                let ended = match phase {
                    Phase::Cancel => TouchPhase::Cancelled,
                    _ => TouchPhase::Ended,
                };
                (Hand::Spent(left), vec![pinch(&pair, 0.0, ended)])
            }
            (Phase::Up | Phase::Cancel, Hand::Spent(left)) if left == id => (Hand::Off, Vec::new()),
            // Another finger, or one the system never said went down.
            (_, hand) => (hand, Vec::new()),
        };
        self.hand = hand;
        said.extend((was && !self.down()).then(|| leave(at)));
        said
    }

    /// One finger moved: a pan once it is past the slop.
    fn pan(&mut self, finger: Finger, at: Point<Pixels>, now: Instant) -> (Finger, Vec<PlatformInput>) {
        let panning = !finger.held && (finger.panning || far(finger.start, at));
        let begun = panning && !finger.panning;
        let by = Point { x: at.x - finger.last.x, y: at.y - finger.last.y };
        let mut trail = finger.trail.clone();
        trail.push_back((now, at));
        trail.retain(|(when, _)| now.duration_since(*when) <= RECENT);
        let said = match (panning, begun, by == Point::default()) {
            (false, _, _) | (true, false, true) => Vec::new(),
            // The pan begins with the whole way the finger went.
            (true, true, _) => vec![wheel(finger.start, Point { x: at.x - finger.start.x, y: at.y - finger.start.y }, TouchPhase::Started)],
            (true, false, false) => vec![wheel(finger.start, by, TouchPhase::Moved)],
        };
        (Finger { last: at, panning, trail, ..finger }, said)
    }

    /// One finger lifted: a tap, the end of a pan (coasting on if it was
    /// let go moving), or nothing after a long press.
    fn lift(&mut self, finger: Finger, now: Instant) -> Vec<PlatformInput> {
        match (finger.held, finger.panning) {
            (true, _) => Vec::new(),
            (false, false) => press(finger.start, MouseButton::Left),
            (false, true) => {
                self.coast = Coast::of(&finger.trail, finger.start, now);
                match self.coast {
                    Some(_) => Vec::new(),
                    None => vec![wheel(finger.start, Point::default(), TouchPhase::Ended)],
                }
            }
        }
    }

    /// What goes on at `now` with no finger moving: a coasting pan turns
    /// the wheel on, slower each time; a finger held still long enough
    /// presses the right button.
    pub fn step(&mut self, now: Instant) -> Vec<PlatformInput> {
        let mut said = Vec::new();
        match &mut self.hand {
            Hand::One(finger) if !finger.panning && !finger.held && now.duration_since(finger.since) >= HOLD => {
                finger.held = true;
                said.extend(press(finger.start, MouseButton::Right));
            }
            _ => {}
        }
        let Some(coast) = self.coast else { return said };
        let (by, next) = coast.step(now);
        self.coast = next;
        // Slow enough, it stops where it is.
        said.push(match next {
            Some(_) => wheel(coast.at, by, TouchPhase::Moved),
            None => wheel(coast.at, Point::default(), TouchPhase::Ended),
        });
        said
    }
}
