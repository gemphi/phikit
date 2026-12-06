//! A room's call begun from its title and worked from the call's own
//! buttons, pressed on the window's own stage: this window joins over
//! a real line, mutes and ends the call.

use std::sync::Arc;

use super::peer::{calling, until};
use crate::board::lock;

#[cfg(not(target_family = "wasm"))]
#[test]
fn step_11_i_begin_a_call_from_a_room_s_title_mute_and_end_it() {
    use std::rc::Rc;

    use appkit::pui::PApp;
    use appkit::pui::core::PMode;

    use super::tools::{icon, tool};
    use super::{DESK, press, shown, site};
    use crate::Phiogy;
    let board = Phiogy::board();
    let line = super::exchange::line_on(Arc::clone(&board));
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Arc::clone(&board), Ok(line.at()), None);
    let mut stage = app.stage();
    stage.lay(DESK, PMode::of_width(DESK.width));
    let has = |stage: &appkit::pui::window::PStage, text: &str| shown(stage, &look).contains(&text.to_string());
    // Out of a call the room's title has the two tools that begin one,
    // and no Join: nobody is calling.
    assert!(icon(&stage, &look, "phone").is_some() && icon(&stage, &look, "video").is_some() && !has(&stage, "Join"));
    assert!(tool(&mut stage, &look, "phone"));
    // The line has this window as a caller of the room, as it has a page.
    until("this window is in the call", || app.desk().calling().is_some_and(|seen| seen.joined));
    let me = app.desk().me().expect("it has a name on the line");
    assert_eq!(calling(&board, "phiogy/lora"), std::slice::from_ref(&me));
    // The window lays itself out for every frame: the call has a place.
    stage.lay(DESK, PMode::of_width(DESK.width));
    // The room says so: this window among the callers as You, and the
    // call's buttons, mute and end among them; never what carries it. The
    // tools that begin a call are gone from the title.
    let text = shown(&stage, &look);
    // (Its name on the line is cut to the column's width.)
    let named = text.iter().any(|line| line == &me || line.strip_suffix('…').or(line.strip_suffix("...")).is_some_and(|cut| !cut.is_empty() && me.starts_with(cut)));
    assert!(["In the call", "You", "Mute", "End the call"].iter().all(|line| text.contains(&line.to_string())) && named, "{text:?}");
    assert!(!text.iter().any(|line| line.contains("stand-in") || line.contains("Carried")), "{text:?}");
    assert!(icon(&stage, &look, "phone").is_none() && !has(&stage, "Join"));
    // Mute, and the pill offers the way back.
    assert!(press(&mut stage, &look, "Mute"));
    until("it is muted", || app.desk().calling().is_some_and(|seen| seen.quiet));
    assert!(has(&stage, "Unmute") && !has(&stage, "Mute"));
    // In another room it is not in that room's call: one can be begun.
    assert!(app.desk().show("lobby"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(icon(&stage, &look, "phone").is_some() && !has(&stage, "End the call"));
    assert!(app.desk().show("lora"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // End the call: the line lets it go.
    assert!(press(&mut stage, &look, "End the call"));
    until("the line let it go", || lock(&board).open().is_empty());
    assert!(icon(&stage, &look, "phone").is_some() && !has(&stage, "End the call"));
}

#[test]
fn with_no_line_there_is_no_call_to_join() {
    use appkit::pui::PApp;
    // A window that says its line is where nothing listens.
    let look = std::rc::Rc::new(crate::Phiogy::look(""));
    let app = crate::Phiogy::holding(std::rc::Rc::clone(&look), super::site(), crate::Phiogy::board(), Ok("localhost:9".to_string()), None);
    let mut stage = app.stage();
    stage.lay(super::DESK, appkit::pui::core::PMode::of_width(super::DESK.width));
    app.desk().join();
    assert!(app.desk().calling().is_none());
    // In plain words, with Try again; what the system said is the developer's.
    stage.lay(super::DESK, appkit::pui::core::PMode::of_width(super::DESK.width));
    let text = super::shown(&stage, &look);
    assert!(text.contains(&"Can't reach the call.".to_string()) && text.contains(&"Try again".to_string()), "{text:?}");
    assert!(!app.desk().refused.borrow().is_empty() && !text.join(" ").contains(app.desk().refused.borrow().as_str()), "{text:?}");
    app.desk().leave();
    stage.lay(super::DESK, appkit::pui::core::PMode::of_width(super::DESK.width));
    assert!(!super::shown(&stage, &look).join(" ").contains("Can't reach the call."));
}

#[cfg(not(target_family = "wasm"))]
#[test]
fn a_call_that_could_not_be_reached_is_joined_by_try_again() {
    use std::rc::Rc;

    use appkit::pui::PApp;
    use appkit::pui::core::PMode;

    use super::{DESK, HAND, press, shown, site};
    use crate::Phiogy;
    for size in [DESK, HAND] {
        let board = Phiogy::board();
        let line = super::exchange::line_on(Arc::clone(&board));
        let look = Rc::new(Phiogy::look(""));
        let app = Phiogy::holding(Rc::clone(&look), site(), Arc::clone(&board), Ok(line.at()), None);
        let mut stage = app.stage();
        // As if the line had not answered when the call was asked for.
        *app.desk().refused.borrow_mut() = "connection refused (os error 10061)".to_string();
        stage.lay(size, PMode::of_width(size.width));
        let text = shown(&stage, &look);
        assert!(text.contains(&"Can't reach the call.".to_string()) && !text.join(" ").contains("os error"), "{text:?}");
        assert!(press(&mut stage, &look, "Try again"));
        until("this window is in the call", || app.desk().calling().is_some_and(|seen| seen.joined));
        stage.lay(size, PMode::of_width(size.width));
        assert!(!shown(&stage, &look).contains(&"Try again".to_string()));
        app.desk().leave();
    }
}
