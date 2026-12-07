//! What a finger does, at a desk: the touches a phone would send, and
//! the pointer's events they become. Time is a clock the test moves.

use std::time::{Duration, Instant};

use gpui::{PlatformInput, Point, ScrollDelta, TouchPhase, px};

use crate::touch::{HOLD, Phase, SLOP, Touch};

fn at(x: f32, y: f32) -> Point<gpui::Pixels> {
    Point { x: px(x), y: px(y) }
}

/// A clock that only moves when it is told.
struct Clock(Instant);

impl Clock {
    fn new() -> Clock {
        Clock(Instant::now())
    }

    fn after(&mut self, millis: u64) -> Instant {
        self.0 += Duration::from_millis(millis);
        self.0
    }
}

/// The kinds of what came out, in order, with a wheel's turn and a
/// press's place.
fn said(input: &[PlatformInput]) -> Vec<String> {
    input
        .iter()
        .map(|input| match input {
            PlatformInput::MouseMove(event) => format!("move {:?}", (event.position.x.as_f32(), event.position.y.as_f32())),
            PlatformInput::MouseDown(event) => format!("down {:?} {:?}", event.button, (event.position.x.as_f32(), event.position.y.as_f32())),
            PlatformInput::MouseUp(event) => format!("up {:?} {:?}", event.button, (event.position.x.as_f32(), event.position.y.as_f32())),
            PlatformInput::ScrollWheel(event) => match event.delta {
                ScrollDelta::Pixels(by) => format!("wheel {:?} {:?}", event.touch_phase, (by.x.as_f32(), by.y.as_f32())),
                ScrollDelta::Lines(_) => "lines".into(),
            },
            PlatformInput::MouseExited(event) => format!("left {:?}", (event.position.x.as_f32(), event.position.y.as_f32())),
            PlatformInput::Pinch(event) => format!("pinch {:?} {:.2} at {:?}", event.phase, event.delta, (event.position.x.as_f32(), event.position.y.as_f32())),
            other => format!("{other:?}"),
        })
        .collect()
}

/// How far the wheels in what came out turned, down the screen.
fn turned(input: &[PlatformInput]) -> f32 {
    input
        .iter()
        .map(|input| match input {
            PlatformInput::ScrollWheel(event) => match event.delta {
                ScrollDelta::Pixels(by) => by.y.as_f32(),
                ScrollDelta::Lines(_) => 0.0,
            },
            _ => 0.0,
        })
        .sum()
}

#[test]
fn a_finger_that_lifts_where_it_went_down_is_a_press_and_a_let_go_on_the_lift() {
    let (mut touch, mut clock) = (Touch::default(), Clock::new());
    assert_eq!(said(&touch.feel(1, Phase::Down, at(40.0, 60.0), clock.after(0))), ["move (40.0, 60.0)"]);
    // A tremble inside the slop is still a tap, pressed where it began.
    assert!(touch.feel(1, Phase::Move, at(43.0, 62.0), clock.after(30)).is_empty());
    assert_eq!(said(&touch.feel(1, Phase::Up, at(43.0, 62.0), clock.after(30))), ["down Left (40.0, 60.0)", "up Left (40.0, 60.0)", "left (43.0, 62.0)"]);
    assert!(!touch.down());
}

#[test]
fn a_finger_that_moves_past_the_slop_turns_the_wheel_by_as_far_as_it_went_and_presses_nothing() {
    let (mut touch, mut clock) = (Touch::default(), Clock::new());
    touch.feel(1, Phase::Down, at(100.0, 300.0), clock.after(0));
    let far = 300.0 - SLOP.as_f32() - 2.0;
    // The pan begins with the whole way, at where the finger went down.
    assert_eq!(said(&touch.feel(1, Phase::Move, at(100.0, far), clock.after(40))), [format!("wheel Started (0.0, {:?})", far - 300.0)]);
    assert_eq!(said(&touch.feel(1, Phase::Move, at(100.0, far - 30.0), clock.after(40))), ["wheel Moved (0.0, -30.0)"]);
    // Held still before it lifts, it does not coast.
    clock.after(300);
    assert_eq!(said(&touch.feel(1, Phase::Up, at(100.0, far - 30.0), clock.after(10))), ["wheel Ended (0.0, 0.0)".to_string(), format!("left (100.0, {:?})", far - 30.0)]);
    assert!(!touch.down() && !touch.coasting());
}

#[test]
fn a_pan_let_go_while_moving_coasts_on_the_same_way_slower_each_frame_until_it_stops() {
    let (mut touch, mut clock) = (Touch::default(), Clock::new());
    touch.feel(1, Phase::Down, at(100.0, 1000.0), clock.after(0));
    // A flick up the screen: 40 points each 16 ms, 2500 a second.
    let mut y = 1000.0;
    for _ in 0..6 {
        y -= 40.0;
        touch.feel(1, Phase::Move, at(100.0, y), clock.after(16));
    }
    assert_eq!(said(&touch.feel(1, Phase::Up, at(100.0, y), clock.after(16))), [format!("left (100.0, {y:?})")]);
    assert!(touch.coasting());
    let mut each = Vec::new();
    let mut frames = 0;
    while touch.coasting() && frames < 1000 {
        each.push(turned(&touch.step(clock.after(16))));
        frames += 1;
    }
    // On the way the finger went, each turn smaller than the one before.
    assert!(each[0] < -20.0, "the first frame coasts on: {each:?}");
    assert!(each.windows(2).all(|two| two[1] >= two[0]), "it slows every frame: {each:?}");
    // It stops within a couple of seconds, and the last says so.
    assert!(frames < 200, "it stops: {frames} frames");
    assert_eq!(*each.last().unwrap(), 0.0);
    let went: f32 = each.iter().sum();
    assert!((-1500.0..-400.0).contains(&went), "a flick goes a fair way: {went}");
}

#[test]
fn a_quick_flick_that_says_its_way_only_as_it_lifts_still_pans_all_of_it_and_coasts() {
    let (mut touch, mut clock) = (Touch::default(), Clock::new());
    touch.feel(1, Phase::Down, at(100.0, 300.0), clock.after(0));
    // The system handed one move inside the slop, then the lift 500 lower.
    assert!(touch.feel(1, Phase::Move, at(100.0, 303.0), clock.after(20)).is_empty());
    let lifted = touch.feel(1, Phase::Up, at(100.0, 800.0), clock.after(40));
    assert_eq!(said(&lifted), ["wheel Started (0.0, 500.0)", "left (100.0, 800.0)"]);
    assert!(touch.coasting());
}

#[test]
fn a_finger_on_a_coasting_list_stops_it_and_presses_nothing() {
    let (mut touch, mut clock) = (Touch::default(), Clock::new());
    touch.feel(1, Phase::Down, at(100.0, 800.0), clock.after(0));
    (1..=5).for_each(|step| _ = touch.feel(1, Phase::Move, at(100.0, 800.0 - step as f32 * 40.0), clock.after(16)));
    touch.feel(1, Phase::Up, at(100.0, 600.0), clock.after(16));
    touch.step(clock.after(16));
    assert!(touch.coasting());
    assert_eq!(said(&touch.feel(2, Phase::Down, at(50.0, 50.0), clock.after(16))), ["wheel Ended (0.0, 0.0)", "move (50.0, 50.0)"]);
    assert!(!touch.coasting());
}

#[test]
fn a_finger_held_still_is_the_right_button_once_and_its_lift_presses_nothing_more() {
    let (mut touch, mut clock) = (Touch::default(), Clock::new());
    touch.feel(1, Phase::Down, at(70.0, 90.0), clock.after(0));
    assert!(touch.step(clock.after(HOLD.as_millis() as u64 - 100)).is_empty());
    assert_eq!(said(&touch.step(clock.after(150))), ["down Right (70.0, 90.0)", "up Right (70.0, 90.0)"]);
    assert!(touch.step(clock.after(300)).is_empty());
    // Held, it neither pans nor taps.
    assert!(touch.feel(1, Phase::Move, at(70.0, 200.0), clock.after(16)).is_empty());
    assert_eq!(said(&touch.feel(1, Phase::Up, at(70.0, 200.0), clock.after(16))), ["left (70.0, 200.0)"]);
}

#[test]
fn two_fingers_are_a_pinch_by_how_far_apart_they_grow_at_their_middle() {
    let (mut touch, mut clock) = (Touch::default(), Clock::new());
    touch.feel(1, Phase::Down, at(100.0, 400.0), clock.after(0));
    assert_eq!(said(&touch.feel(2, Phase::Down, at(300.0, 400.0), clock.after(20))), ["pinch Started 0.00 at (200.0, 400.0)"]);
    // Apart from 200 to 300: half as far again.
    assert_eq!(said(&touch.feel(2, Phase::Move, at(400.0, 400.0), clock.after(16))), ["pinch Moved 0.50 at (250.0, 400.0)"]);
    // Closer, from 300 to 150: half.
    assert_eq!(said(&touch.feel(1, Phase::Move, at(250.0, 400.0), clock.after(16))), ["pinch Moved -0.50 at (325.0, 400.0)"]);
    // One lifts: the pinch ends; the other does nothing till it lifts too.
    assert_eq!(said(&touch.feel(1, Phase::Up, at(250.0, 400.0), clock.after(16))), ["pinch Ended 0.00 at (325.0, 400.0)"]);
    assert!(touch.feel(2, Phase::Move, at(10.0, 10.0), clock.after(16)).is_empty());
    assert!(touch.down());
    assert_eq!(said(&touch.feel(2, Phase::Up, at(10.0, 10.0), clock.after(16))), ["left (10.0, 10.0)"]);
    assert!(!touch.down());
}

#[test]
fn a_second_finger_ends_a_pan_and_a_finger_the_system_takes_leaves_nothing_done() {
    let (mut touch, mut clock) = (Touch::default(), Clock::new());
    touch.feel(1, Phase::Down, at(10.0, 10.0), clock.after(0));
    touch.feel(1, Phase::Move, at(10.0, 60.0), clock.after(16));
    assert_eq!(said(&touch.feel(2, Phase::Down, at(200.0, 60.0), clock.after(16)))[0], "wheel Ended (0.0, 0.0)");
    touch.feel(2, Phase::Cancel, at(200.0, 60.0), clock.after(16));
    touch.feel(1, Phase::Up, at(10.0, 60.0), clock.after(16));
    assert!(!touch.down());
    // Taken while it was a tap, nothing is pressed.
    touch.feel(3, Phase::Down, at(10.0, 10.0), clock.after(16));
    assert_eq!(said(&touch.feel(3, Phase::Cancel, at(10.0, 10.0), clock.after(16))), ["left (10.0, 10.0)"]);
    // Taken while it was a pan, the pan ends as cancelled.
    touch.feel(4, Phase::Down, at(10.0, 10.0), clock.after(16));
    touch.feel(4, Phase::Move, at(10.0, 60.0), clock.after(16));
    assert!(matches!(touch.feel(4, Phase::Cancel, at(10.0, 60.0), clock.after(16)).as_slice(), [PlatformInput::ScrollWheel(event), PlatformInput::MouseExited(_)] if event.touch_phase == TouchPhase::Cancelled));
}
