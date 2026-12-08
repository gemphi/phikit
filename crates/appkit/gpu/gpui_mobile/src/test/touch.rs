//! What a finger does, at a desk: the touches a phone would send, and
//! the pointer's events they become.

use gpui::{MouseButton, PlatformInput, Point, ScrollDelta, TouchPhase, px};

use crate::touch::{Phase, SLOP, Touch};

fn at(x: f32, y: f32) -> Point<gpui::Pixels> {
    Point { x: px(x), y: px(y) }
}

/// The kinds of what came out, in order, with a wheel's turn and a
/// press's place.
fn said(input: &[PlatformInput]) -> Vec<String> {
    input
        .iter()
        .map(|input| match input {
            PlatformInput::MouseMove(event) => format!("move {:?}", (event.position.x.as_f32(), event.position.y.as_f32())),
            PlatformInput::MouseDown(event) if event.button == MouseButton::Left => format!("down {:?}", (event.position.x.as_f32(), event.position.y.as_f32())),
            PlatformInput::MouseUp(event) if event.button == MouseButton::Left => format!("up {:?}", (event.position.x.as_f32(), event.position.y.as_f32())),
            PlatformInput::ScrollWheel(event) => match event.delta {
                ScrollDelta::Pixels(by) => format!("wheel {:?} {:?}", event.touch_phase, (by.x.as_f32(), by.y.as_f32())),
                ScrollDelta::Lines(_) => "lines".into(),
            },
            PlatformInput::MouseExited(event) => format!("left {:?}", (event.position.x.as_f32(), event.position.y.as_f32())),
            other => format!("{other:?}"),
        })
        .collect()
}

#[test]
fn a_finger_that_lifts_where_it_went_down_is_a_press_and_a_let_go_on_the_lift() {
    let mut touch = Touch::default();
    assert_eq!(said(&touch.feel(1, Phase::Down, at(40.0, 60.0))), ["move (40.0, 60.0)"]);
    // A tremble inside the slop is still a tap, pressed where it began.
    assert!(touch.feel(1, Phase::Move, at(43.0, 62.0)).is_empty());
    assert_eq!(said(&touch.feel(1, Phase::Up, at(43.0, 62.0))), ["down (40.0, 60.0)", "up (40.0, 60.0)", "left (43.0, 62.0)"]);
    assert!(!touch.down());
}

#[test]
fn a_finger_that_moves_past_the_slop_turns_the_wheel_by_as_far_as_it_went_and_presses_nothing() {
    let mut touch = Touch::default();
    touch.feel(1, Phase::Down, at(100.0, 300.0));
    let far = 300.0 - SLOP.as_f32() - 2.0;
    // The pan begins with the whole way, at where the finger went down.
    assert_eq!(said(&touch.feel(1, Phase::Move, at(100.0, far))), [format!("wheel Started (0.0, {:?})", far - 300.0)]);
    assert_eq!(said(&touch.feel(1, Phase::Move, at(100.0, far - 30.0))), ["wheel Moved (0.0, -30.0)"]);
    assert_eq!(said(&touch.feel(1, Phase::Up, at(100.0, far - 30.0))), ["wheel Ended (0.0, 0.0)".to_string(), format!("left (100.0, {:?})", far - 30.0)]);
    assert!(!touch.down());
}

#[test]
fn a_second_finger_is_not_followed_and_a_finger_the_system_takes_leaves_nothing_done() {
    let mut touch = Touch::default();
    touch.feel(1, Phase::Down, at(10.0, 10.0));
    assert!(touch.feel(2, Phase::Down, at(200.0, 200.0)).is_empty());
    assert!(touch.feel(2, Phase::Up, at(200.0, 200.0)).is_empty());
    // Taken while it was a tap, nothing is pressed; the pointer leaves with it.
    assert_eq!(said(&touch.feel(1, Phase::Cancel, at(10.0, 10.0))), ["left (10.0, 10.0)"]);
    // Taken while it was a pan, the pan ends as cancelled.
    touch.feel(3, Phase::Down, at(10.0, 10.0));
    touch.feel(3, Phase::Move, at(10.0, 60.0));
    assert!(matches!(touch.feel(3, Phase::Cancel, at(10.0, 60.0)).as_slice(), [PlatformInput::ScrollWheel(event), PlatformInput::MouseExited(_)] if event.touch_phase == TouchPhase::Cancelled));
}
