//! Phiogy closed by itself last time: the window that says so, what the report that went held, and Carry on.

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode, PPoint};
use appkit::pui::state::PState;
use appkit::pui::window::PDeed;

use super::{DESK, drawn, shown, staged};
use crate::part::crash::{CRASH, FACT};

#[test]
fn a_crash_last_time_is_told_with_what_was_sent_and_carry_on_puts_it_away() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    let said = ["index out of bounds", "src/part/room.rs:42", "0.9.0", "12"];
    FACT.iter().zip(said).for_each(|((path, _), value)| desk.shelf.set(path, value));
    assert!(stage.window.apply(&PDeed::Open(CRASH.to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look);
    let word = |name: &str| desk.text.get(name).to_string();
    let lines = [word("crash.title"), word("crash.never"), word("crash.carry"), word("crash.fact.what")];
    assert!(lines.iter().all(|line| text.contains(line)), "{text:?}");
    // The longer line may wrap: its start is enough.
    let opening: String = word("crash.say.1").chars().take(16).collect();
    assert!(text.iter().any(|line| line.starts_with(&opening)), "{text:?}");
    assert!(said.iter().all(|value| text.contains(&value.to_string())), "what the report held is shown: {text:?}");
    let carry = drawn(&stage, &look).iter().rev().find_map(|mark| match mark {
        PMark::Text { at, text, .. } if *text == word("crash.carry") => Some(at.plus(PPoint::new(2.0, 2.0))),
        _ => None,
    });
    stage.send(&PEvent::PointerDown(carry.expect("Carry on is drawn")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(stage.panel().is_none(), "Carry on puts the window away");
}
