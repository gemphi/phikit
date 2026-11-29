//! What this window shows of a call and chooses in it, worked as a hand
//! works it: several screens watched at once, one in focus, one not
//! watched; those with no camera left out; a menu on each tile, with
//! another caller muted or played softer here; and the choices beside
//! the call's buttons: the microphone, the sound out, the camera, which
//! screen or window is shared and how.

use std::rc::Rc;
use std::sync::Arc;

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode, PRect};
use appkit::pui::window::PStage;
use appkit::theme::PLook;
use serde_json::Value;

use super::peer::until;
use super::{DESK, drawn, press, shown, site};
use crate::Phiogy;
use crate::part::call::Shown;
use crate::peer::{Call, Engine, Link, Made, Maker, Own, Stand};

/// A link that agrees as the stand-in's do and brings, besides, a
/// camera's picture and a shared screen's from the other caller.
struct Showing(Box<dyn Link>, Vec<Made>);

impl Link for Showing {
    fn offer(&mut self) {
        self.0.offer();
    }

    fn accept(&mut self, kind: crate::peer::Kind, sdp: &str) {
        self.0.accept(kind, sdp);
    }

    fn candidate(&mut self, body: &Value) {
        self.0.candidate(body);
    }

    fn take(&mut self) -> Vec<Made> {
        [self.0.take(), std::mem::take(&mut self.1)].concat()
    }

    fn close(&mut self) {
        self.0.close();
    }
}

/// The stand-in, whose links show the other caller's camera and screen.
#[derive(Default)]
struct Shows(Stand);

impl Engine for Shows {
    fn link(&mut self, far: &str, ice: &[Value]) -> Box<dyn Link> {
        let seen = |stream: &str, width: u32| Made::Seen(stream.to_string(), 1, width, width * 9 / 16);
        Box::new(Showing(self.0.link(far, ice), vec![seen("main", 640), seen("screen", 1280)]))
    }
    fn camera(&mut self, on: bool) {
        self.0.camera(on);
    }
    fn share(&mut self, on: bool) {
        self.0.share(on);
    }
    fn deaf(&mut self, on: bool) {
        self.0.deaf(on);
    }
    fn choose(&mut self, row: &str, value: &str) {
        self.0.choose(row, value);
    }
    fn loud(&mut self, far: &str, share: f32) {
        self.0.loud(far, share);
    }
    fn survey(&mut self) {
        self.0.survey();
    }
    fn own(&self) -> Own {
        self.0.own()
    }
    fn name(&self) -> &str {
        self.0.name()
    }
}

const OTHER: &str = "phiogy-bbbbbbbb";

/// A window in a call with another caller who has a camera and shares
/// a screen; and that caller, who must be held for the call to go on.
fn two() -> (Phiogy, PStage, Rc<PLook>, Call, crate::exchange::Exchange) {
    let board = Phiogy::board();
    let line = super::exchange::line_on(Arc::clone(&board));
    let look = Rc::new(Phiogy::look(""));
    let maker: Rc<dyn Fn() -> Maker> = Rc::new(|| -> Maker { Box::new(|| Box::new(Shows::default()) as Box<dyn Engine>) });
    let app = Phiogy::holding(Rc::clone(&look), site(), board, Ok(line.at()), None).carried(maker);
    let mut stage = app.stage();
    stage.lay(DESK, PMode::of_width(DESK.width));
    let key = app.desk().key(&app.desk().room());
    let other = Call::start(&line.at(), &key, OTHER, Box::new(|| Box::new(Stand::default()) as Box<dyn Engine>)).expect("the line is there");
    app.desk().join();
    until("the other's screen is seen", || app.desk().calling().is_some_and(|seen| seen.far.iter().any(|far| far.scene().is_some() && far.camera().is_some())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    (app, stage, look, other, line)
}

/// Where each icon of that name was drawn, in order.
fn icons(stage: &PStage, look: &PLook, wanted: &str) -> Vec<PRect> {
    drawn(stage, look).into_iter().filter_map(|mark| match mark {
        PMark::Icon { name, rect, .. } if name == wanted => Some(rect),
        _ => None,
    }).collect()
}

/// A press on the middle of a place, and the window laid again.
fn hit(stage: &mut PStage, at: PRect) -> bool {
    let done = stage.send(&PEvent::PointerDown(at.center()));
    stage.lay(DESK, PMode::of_width(DESK.width));
    done
}

/// A press on words, and the window laid again.
fn on(stage: &mut PStage, look: &PLook, words: &str) -> bool {
    let done = press(stage, look, words);
    stage.lay(DESK, PMode::of_width(DESK.width));
    done
}

#[test]
fn step_68_several_screens_are_watched_at_once_one_in_focus_one_not_watched() {
    let (app, mut stage, look, _other, _line) = two();
    let calling = crate::part::Calling::new(app.desk().clone());
    let tile = calling.tile();
    // This window's face, the other's camera and their screen, and the
    // room's person ringing; each with its menu at its foot, the call's
    // own at its head.
    let screen = tile.iter().find(|one| one.scene).expect("their screen").key.clone();
    assert!(tile.iter().any(|one| one.far == OTHER && matches!(one.shown, Shown::Film(_)) && !one.scene));
    let more = icons(&stage, &look, "more");
    assert_eq!(more.len(), tile.len() + 1, "{more:?}");
    let index = tile.iter().position(|one| one.key == screen).expect("the screen's tile");
    // A screen is said by whose it is: what the other calls themself.
    let whose = tile.iter().find(|one| one.far == OTHER && !one.scene).map(|one| format!("{}'s screen", one.name)).expect("their tile");
    // Its menu: in focus, or not watched.
    assert!(hit(&mut stage, more[index + 1]));
    let text = shown(&stage, &look);
    assert!(text.contains(&"Focus".to_string()) && text.contains(&"Stop watching".to_string()), "{text:?}");
    assert!(on(&mut stage, &look, "Focus"));
    // In focus it is first and widest, the others smaller under it.
    let room = super::rect(&stage, "room");
    let picture: Vec<PRect> = drawn(&stage, &look).into_iter().filter_map(|mark| match mark {
        PMark::Picture { name, rect, .. } if name.starts_with("call/") && room.contains(rect.center()) => Some(rect),
        _ => None,
    }).collect();
    assert!(picture.len() >= 2 && picture[0].size.width > picture[1].size.width * 2.0 && picture[0].origin.y < picture[1].origin.y, "{picture:?}");
    // Not watched, it is a card that says whose it is, with Watch.
    let more = icons(&stage, &look, "more");
    assert!(hit(&mut stage, more[1]));
    assert!(shown(&stage, &look).contains(&"Show every tile".to_string()));
    assert!(on(&mut stage, &look, "Stop watching"));
    let text = shown(&stage, &look);
    assert!(text.contains(&whose) && text.contains(&"Watch".to_string()), "{text:?}");
    // Watch puts it in focus again; the streams beside the buttons stop
    // watching every one at once.
    assert!(on(&mut stage, &look, "Watch"));
    assert!(!shown(&stage, &look).contains(&whose));
    assert!(on(&mut stage, &look, "Streams"));
    let text = shown(&stage, &look);
    assert!(text.contains(&whose) && text.contains(&"Stop watching every stream".to_string()), "{text:?}");
    assert!(on(&mut stage, &look, "Stop watching every stream"));
    assert!(shown(&stage, &look).contains(&whose) && shown(&stage, &look).contains(&"Watch".to_string()));
}

#[test]
fn step_69_those_with_no_camera_are_left_out_and_shown_again() {
    let (_app, mut stage, look, _other, _line) = two();
    let faces = |stage: &PStage| drawn(stage, &look).into_iter().filter(|mark| matches!(mark, PMark::Text { text, .. } if text == "Ringing")).count();
    assert_eq!(faces(&stage), 1);
    let more = icons(&stage, &look, "more");
    assert!(hit(&mut stage, more[0]));
    assert!(on(&mut stage, &look, "Show who has no camera"));
    // This window's face and the room's person ringing are gone; the
    // other's camera and screen stay.
    assert_eq!(faces(&stage), 0);
    assert_eq!(icons(&stage, &look, "more").len(), 3);
    let more = icons(&stage, &look, "more");
    assert!(hit(&mut stage, more[0]));
    assert!(on(&mut stage, &look, "Show who has no camera"));
    assert_eq!(faces(&stage), 1);
}

#[test]
fn step_70_another_caller_is_muted_here_and_played_softer_here() {
    let (app, mut stage, look, _other, _line) = two();
    let calling = crate::part::Calling::new(app.desk().clone());
    let index = calling.tile().iter().position(|one| one.far == OTHER && !one.scene).expect("their tile");
    let more = icons(&stage, &look, "more");
    assert!(hit(&mut stage, more[index + 1]));
    let text = shown(&stage, &look);
    assert!(text.contains(&"Mute".to_string()) && text.contains(&"Volume".to_string()), "{text:?}");
    let loud = |app: &Phiogy| app.desk().calling().map_or(1.0, |seen| seen.own.loud(OTHER));
    assert!(on(&mut stage, &look, "Mute"));
    until("they are muted here", || loud(&app) == 0.0);
    // The menu stays open: muted here, the press reads Unmute, and
    // gives them back at full.
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(on(&mut stage, &look, "Unmute"));
    until("they are heard again", || loud(&app) == 1.0);
    // The slider under Volume: a press at its left end is the least step.
    stage.lay(DESK, PMode::of_width(DESK.width));
    let volume = super::written(&stage, &look, "Volume").expect("the slider's words");
    // The slider's steps are what may be pressed under its words: the
    // first, at its left, is the least.
    let mut sheet = appkit::pui::core::PSheet::new(look.as_ref());
    stage.draw(&mut sheet);
    let step = sheet.press.clone().into_iter().filter(|rect| rect.origin.y > volume.y && (rect.origin.x - volume.x).abs() < 4.0).min_by(|a, b| a.origin.y.total_cmp(&b.origin.y));
    let step = step.unwrap_or_else(|| panic!("a step under {volume:?} among {:?}", sheet.press.clone()));
    assert!(stage.send(&PEvent::PointerDown(step.center())), "{step:?} in {:?}", super::rect(&stage, "room"));
    until("they are played at the least", || loud(&app) == 0.0);
    // The slider keeps the menu open; nobody else hears of any of it.
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(shown(&stage, &look).contains(&"Volume".to_string()));
    assert!(app.desk().calling().is_some_and(|seen| seen.far.iter().all(|far| !far.quiet)));
}

#[test]
fn step_71_the_arrows_by_the_buttons_choose_the_microphone_the_camera_and_the_screen() {
    let (app, mut stage, look, _other, _line) = two();
    let chose = |app: &Phiogy, row: &str| app.desk().calling().map(|seen| seen.own.chose(row).to_string()).unwrap_or_default();
    // The voice's arrow: the microphones and the sound outs the engine
    // offers, each after the system's default, and the sound off.
    let arrow = icons(&stage, &look, "chevron-up");
    assert_eq!(arrow.len(), 3, "{arrow:?}");
    assert!(hit(&mut stage, arrow[0]));
    until("the devices are listed", || app.desk().calling().is_some_and(|seen| !seen.own.gear.is_empty()));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look);
    let wanted = ["Microphone", "System default", "Stand-in tone", "Stand-in hum", "Sound out", "Stand-in sound out", "Sound off"];
    assert!(wanted.iter().all(|line| text.contains(&line.to_string())), "{text:?}");
    assert!(on(&mut stage, &look, "Stand-in hum"));
    until("the microphone is chosen", || chose(&app, "mic.pick") == "hum");
    // The camera's.
    let arrow = icons(&stage, &look, "chevron-up");
    assert!(hit(&mut stage, arrow[1]));
    assert!(on(&mut stage, &look, "Second stand-in camera"));
    until("the camera is chosen", || chose(&app, "camera.pick") == "ramp-two");
    // The screen's: how many pictures a second, how high, and which
    // screen or window; a window chosen is shared at once.
    let arrow = icons(&stage, &look, "chevron-up");
    assert!(hit(&mut stage, arrow[2]));
    let text = shown(&stage, &look);
    let wanted = ["Pictures a second", "30 a second", "Size", "1080p", "As the screen is", "Share", "Stand-in window"];
    assert!(wanted.iter().all(|line| text.contains(&line.to_string())), "{text:?}");
    assert!(on(&mut stage, &look, "30 a second"));
    until("the pictures a second are chosen", || chose(&app, "scene.frame") == "30");
    let arrow = icons(&stage, &look, "chevron-up");
    assert!(hit(&mut stage, arrow[2]));
    assert!(on(&mut stage, &look, "Stand-in window"));
    until("the window is shared", || app.desk().calling().is_some_and(|seen| seen.own.screen) && chose(&app, "scene.pick") == "window:1");
    stage.lay(DESK, PMode::of_width(DESK.width));
    // Shared, the screen's menu ends with the way to stop.
    let arrow = icons(&stage, &look, "chevron-up");
    assert!(hit(&mut stage, arrow[2]));
    assert!(on(&mut stage, &look, "Stop sharing"));
    until("the screen is not shared", || app.desk().calling().is_some_and(|seen| !seen.own.screen));
}
