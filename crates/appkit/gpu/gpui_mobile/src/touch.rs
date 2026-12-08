//! A finger on the glass, as what a desk's pointer does. gpui hands raw
//! touches on but turns none of them into a press, so the phone does it
//! here, the same on Android and iOS:
//!
//! * a finger that lifts where it went down (within the slop) is a tap:
//!   a press and a let-go there, on the lift, so a finger that only
//!   began a drag presses nothing;
//! * a finger that moves further is a pan: the wheel turned by as far as
//!   it moved, at where it went down, so what was under it scrolls with
//!   the finger;
//! * a second finger while one is down is not followed;
//! * the last finger off the glass takes the pointer with it: the pointer
//!   leaves the window, as a desk's does, so what lit under it (a
//!   control's name shown over it) goes out instead of staying lit.

use gpui::{Modifiers, MouseButton, MouseDownEvent, MouseExitEvent, MouseMoveEvent, MouseUpEvent, Pixels, PlatformInput, Point, ScrollDelta, ScrollWheelEvent, TouchPhase, px};

/// How far a finger moves before a tap becomes a pan, in points.
pub const SLOP: Pixels = px(8.);
/// How long a finger is held still before its lift is a hold, not a tap.
pub const HOLD: std::time::Duration = std::time::Duration::from_millis(500);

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

#[derive(Clone, Copy, Debug)]
struct Finger {
    id: u64,
    start: Point<Pixels>,
    last: Point<Pixels>,
    panning: bool,
    /// When it went down: held still past `HOLD`, its lift is a hold.
    since: std::time::Instant,
}

/// The finger followed, if one is down.
#[derive(Default, Debug)]
pub struct Touch {
    finger: Option<Finger>,
}

fn far(from: Point<Pixels>, to: Point<Pixels>) -> bool {
    let (x, y) = ((to.x - from.x).as_f32(), (to.y - from.y).as_f32());
    (x * x + y * y).sqrt() >= SLOP.as_f32()
}

fn wheel(at: Point<Pixels>, by: Point<Pixels>, phase: TouchPhase) -> PlatformInput {
    PlatformInput::ScrollWheel(ScrollWheelEvent { position: at, delta: ScrollDelta::Pixels(by), modifiers: Modifiers::default(), touch_phase: phase })
}

fn tap(at: Point<Pixels>) -> Vec<PlatformInput> {
    press(at, MouseButton::Left)
}

/// A finger held still and lifted: the right button, as a desk has it.
fn hold(at: Point<Pixels>) -> Vec<PlatformInput> {
    press(at, MouseButton::Right)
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

impl Touch {
    /// Whether a finger is down.
    pub fn down(&self) -> bool {
        self.finger.is_some()
    }

    /// What a finger did, as the pointer's events, in the window's points.
    pub fn feel(&mut self, id: u64, phase: Phase, at: Point<Pixels>) -> Vec<PlatformInput> {
        let was = self.down();
        let held = self.finger.filter(|finger| finger.id == id);
        let mut said = match (phase, held) {
            (Phase::Down, None) if self.finger.is_none() => {
                self.finger = Some(Finger { id, start: at, last: at, panning: false, since: std::time::Instant::now() });
                // The pointer is where the finger is, for what lights under it.
                vec![PlatformInput::MouseMove(MouseMoveEvent { position: at, pressed_button: None, modifiers: Modifiers::default() })]
            }
            (Phase::Move, Some(finger)) => {
                let panning = finger.panning || far(finger.start, at);
                let begun = panning && !finger.panning;
                self.finger = Some(Finger { last: at, panning, ..finger });
                let by = Point { x: at.x - finger.last.x, y: at.y - finger.last.y };
                match (panning, begun) {
                    (false, _) => Vec::new(),
                    // The pan begins with the whole way the finger went.
                    (true, true) => vec![wheel(finger.start, Point { x: at.x - finger.start.x, y: at.y - finger.start.y }, TouchPhase::Started)],
                    (true, false) => vec![wheel(finger.start, by, TouchPhase::Moved)],
                }
            }
            (Phase::Up, Some(finger)) => {
                self.finger = None;
                match (finger.panning, finger.since.elapsed() >= HOLD) {
                    (true, _) => vec![wheel(finger.start, Point::default(), TouchPhase::Ended)],
                    (false, true) => hold(finger.start),
                    (false, false) => tap(finger.start),
                }
            }
            (Phase::Cancel, Some(finger)) => {
                self.finger = None;
                match finger.panning {
                    true => vec![wheel(finger.start, Point::default(), TouchPhase::Cancelled)],
                    false => Vec::new(),
                }
            }
            // Another finger, or one the system never said went down.
            _ => Vec::new(),
        };
        said.extend((was && !self.down()).then(|| leave(at)));
        said
    }
}
