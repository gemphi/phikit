//! Signed in is not in: the window a person the house has not let in meets says where they stand, by their state;
//! the invitation code's line and Come in show only while they are invited; Look again with no Phiora to ask keeps
//! nobody out.

use std::rc::Rc;

use appkit::pui::core::{PEvent, PMark, PMode, PPoint};
use appkit::pui::state::PState;
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::PLook;

use super::{DESK, drawn, shown, staged, ticked};
use crate::Phiogy;
use crate::part::standing::STANDING;

/// The window open for a person in that state, and the lines it shows.
fn standing(state: &str) -> (Phiogy, PStage, Rc<PLook>, Vec<String>) {
    let (app, mut stage, look) = staged(DESK);
    app.desk().shelf.set("standing/state", state);
    assert!(stage.window.apply(&PDeed::Open(STANDING.to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look);
    (app, stage, look, text)
}

#[test]
fn one_invited_is_asked_for_the_code_and_may_come_in() {
    let (app, _, _, text) = standing("invited");
    let word = |name: &str| app.desk().text.get(name).to_string();
    let opening: String = word("standing.invited.1").chars().take(16).collect();
    assert!(text.iter().any(|line| line.starts_with(&opening)), "{text:?}");
    let lines = [word("standing.title"), word("standing.code.hint"), word("standing.enter"), word("standing.out")];
    assert!(lines.iter().all(|line| text.contains(line)), "{text:?}");
}

#[test]
fn one_asking_is_told_they_are_on_the_list_with_no_code_to_type() {
    let (app, _, _, text) = standing("asked");
    let word = |name: &str| app.desk().text.get(name).to_string();
    let opening: String = word("standing.asked.2").chars().take(16).collect();
    assert!(text.iter().any(|line| line.starts_with(&opening)), "{text:?}");
    assert!(!text.contains(&word("standing.code.hint")) && !text.contains(&word("standing.enter")), "{text:?}");
    assert!(text.contains(&word("standing.again")), "{text:?}");
}

#[test]
fn look_again_with_no_phiora_to_ask_keeps_nobody_out() {
    let (app, mut stage, look, _) = standing("asked");
    let again = app.desk().text.get("standing.again").to_string();
    let at = drawn(&stage, &look).iter().rev().find_map(|mark| match mark {
        PMark::Text { at, text, .. } if *text == again => Some(at.plus(PPoint::new(2.0, 2.0))),
        _ => None,
    });
    stage.send(&PEvent::PointerDown(at.expect("Look again is drawn")));
    ticked(&mut stage, |stage| stage.window.modal() != Some(STANDING));
    // Put away; a machine not yet joined to the work sync is taken there next, as after signing in.
    assert_ne!(stage.window.modal(), Some(STANDING), "the window is put away");
}
