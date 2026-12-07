//! The phone's flows as screens of the path (`data/screen.tsv`): a screen
//! of our own before each system permission dialog, saying why, with
//! Allow and Not now (`part/permit.rs`); the picture of the person, from
//! the camera or their files (`way/phone.rs`); and sharing out by a
//! thing's address (`part/web.rs`). And the words the system answers with.

use appkit::pui::core::{PEvent, PFit, PMark, PMode};
use appkit::pui::path::PScreens;
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::PLook;

use super::{HAND, drawn, press, shown, staged};
use crate::data;
use crate::part::Way;
use crate::part::permit::{CAMERA, MICROPHONE, PHOTOS};

/// Go to a screen of the path, in a hand.
fn go(stage: &mut PStage, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    lay(stage);
}

/// Lay the hand out again, after what was wished for.
fn lay(stage: &mut PStage) {
    stage.lay(HAND, PMode::of_width(HAND.width));
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

/// Whether those words are shown, over the lines a hand wraps them to.
fn says(stage: &PStage, look: &PLook, words: &str) -> bool {
    shown(stage, look).join(" ").contains(words)
}

/// A picture of the web's own, copied to a folder of the system's.
fn picture(name: &str) -> String {
    let from = crate::hosted::Hosted::own().place("phiegg:worlds/w_brocade.png").expect("the web's picture");
    let to = std::env::temp_dir().join(format!("phiogy-screen-{}-{name}", std::process::id()));
    std::fs::copy(from, &to).expect("it is copied");
    to.to_string_lossy().to_string()
}

#[test]
fn every_leave_the_table_asks_has_a_screen_that_says_why_with_allow_and_not_now() {
    let table = PScreens::read(data::SCREEN, data::SCREEN_RECORD);
    let (app, mut stage, look) = staged(HAND);
    let permit = &app.desk().permit;
    for what in [CAMERA, MICROPHONE, PHOTOS] {
        let screen = permit.screen(what).unwrap_or_else(|| panic!("{what} has a screen"));
        assert!(table.has(screen), "{screen} is a screen of the path");
        go(&mut stage, screen);
        let text = shown(&stage, &look);
        assert!(text.contains(&"Allow".to_string()) && text.contains(&"Not now".to_string()), "{screen}: {text:?}");
        // One question a screen: a heading, and words under it that name phiogy.
        let parts: Vec<&str> = table.part(screen).map(|line| line.part.as_str()).collect();
        assert_eq!(parts.iter().filter(|part| **part == "heading").count(), 1, "{screen}");
        assert!(table.part(screen).any(|line| line.part == "text" && line.value.contains("phiogy") && !line.value.contains('—')), "{screen}: plain words, a hyphen never a dash");
    }
}

#[test]
fn before_the_camera_the_screen_says_why_and_allow_goes_on_with_the_picture() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    // A phone that has not let the app use the camera: the control for a
    // picture brings the screen, and asks the system nothing yet.
    desk.permit.pretend(false);
    assert!(desk.show("lobby"));
    stage.send(&PEvent::KeyUp(' '));
    assert!(stage.tell("snap"));
    lay(&mut stage);
    assert!(stage.errand().is_empty());
    assert!(says(&stage, &look, "Take pictures in phiogy"), "{:?}", shown(&stage, &look));
    // Not now: back, and nothing asked. The next press asks again.
    assert!(press(&mut stage, &look, "Not now"));
    lay(&mut stage);
    assert!(!says(&stage, &look, "Take pictures in phiogy") && stage.errand().is_empty());
    assert!(stage.tell("snap"));
    lay(&mut stage);
    assert!(says(&stage, &look, "Take pictures in phiogy"));
    // Allow: the screen goes, and the camera is asked for the room's picture.
    assert!(press(&mut stage, &look, "Allow"));
    lay(&mut stage);
    assert_eq!(stage.errand(), [PDeed::Snap("post".to_string())]);
    assert!(!says(&stage, &look, "Take pictures in phiogy"));
    // Said once, the screen is not said again this run: the camera is asked at once.
    assert!(stage.tell("snap"));
    lay(&mut stage);
    assert_eq!(stage.errand(), [PDeed::Snap("post".to_string())]);
    // A phone that lets the app already asks nothing but the camera.
    desk.permit.pretend(true);
    assert!(stage.tell("snap"));
    lay(&mut stage);
    assert_eq!(stage.errand(), [PDeed::Snap("post".to_string())]);
    // What the camera answers is the same word a picked file comes as, and it is posted.
    let said = desk.said().len();
    assert!(stage.tell(&format!("post {}", picture("taken.png"))) && desk.said().len() == said + 1);
}

#[cfg(not(target_family = "wasm"))]
#[test]
fn a_call_asks_for_the_microphone_s_screen_first_and_goes_on_after_allow() {
    use std::rc::Rc;
    use std::sync::Arc;

    use appkit::pui::PApp;

    use super::peer::until;
    use super::site;
    use crate::Phiogy;
    // A line to call on, so the call wanted can go on.
    let board = Phiogy::board();
    let line = super::exchange::line_on(Arc::clone(&board));
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Arc::clone(&board), Ok(line.at()), None);
    let mut stage = app.stage();
    stage.lay(HAND, PMode::of_width(HAND.width));
    let desk = app.desk();
    desk.permit.pretend(false);
    assert!(desk.show("lobby"));
    stage.send(&PEvent::KeyUp(' '));
    desk.dial(false);
    lay(&mut stage);
    assert!(desk.calling().is_none(), "no call before Allow");
    assert!(says(&stage, &look, "Talk in calls"), "{:?}", shown(&stage, &look));
    assert!(press(&mut stage, &look, "Allow"));
    lay(&mut stage);
    until("the call wanted goes on after Allow", || desk.calling().is_some());
    desk.leave();
    // The photos' screen the same way, for the work drawer.
    desk.photos();
    lay(&mut stage);
    assert!(says(&stage, &look, "See your photos in phiogy"), "{:?}", shown(&stage, &look));
}

#[test]
fn change_picture_offers_the_camera_or_a_file_and_the_picture_given_is_the_person_s() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    // Someone Phiora knows by name: a guest has no picture to change.
    desk.kept.seen_as(serde_json::json!({ "id": "me", "name": "Noor", "handle": "noor", "guest": false }));
    go(&mut stage, "edit");
    assert!(press(&mut stage, &look, "Change picture"));
    lay(&mut stage);
    for words in ["A picture of you", "Take a picture", "Pick one from your files"] {
        assert!(says(&stage, &look, words), "{words}: {:?}", shown(&stage, &look));
    }
    // The camera, answered by the word for a portrait; or the person's files.
    assert!(press(&mut stage, &look, "Take a picture"));
    lay(&mut stage);
    assert_eq!(stage.errand(), [PDeed::Snap("portrait".to_string())]);
    assert!(press(&mut stage, &look, "Pick one from your files"));
    lay(&mut stage);
    assert_eq!(stage.errand(), [PDeed::Choose("portrait".to_string())]);
    // The picture the system answers is the person's: kept by its key, and drawn where their letter was.
    let path = picture("face.png");
    assert!(!stage.tell("portrait nowhere.png") && stage.tell(&format!("portrait {path}")));
    let key = desk.choice.get("portrait");
    assert!(key.starts_with("file:///") && !key.contains('\\'), "{key}");
    go(&mut stage, "profile");
    assert!(drawn(&stage, &look).iter().any(|mark| matches!(mark, PMark::Picture { name, fit: PFit::Cover, .. } if *name == key)), "the profile shows the picture");
}

#[test]
fn a_person_a_file_and_the_profile_are_shared_out_by_their_address_on_the_web() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    assert_eq!(desk.address("person", "u_noor"), "https://phiegg.com/phiogy/person/u_noor");
    assert_eq!(desk.address("file", "/room/phiogy/lobby/media/p1.png"), "https://phiegg.com/api/room/phiogy/lobby/media/p1.png");
    assert_eq!(desk.address("nothing", "x"), "");
    desk.share_out("person", "u_noor");
    lay(&mut stage);
    assert_eq!(stage.errand(), [PDeed::Share("https://phiegg.com/phiogy/person/u_noor".to_string())]);
    // The profile's own share icon, and a file's Share, go the same way.
    go(&mut stage, "profile");
    let icon = drawn(&stage, &look).iter().find_map(|mark| match mark {
        PMark::Icon { name, rect, .. } if name == "share-2" => Some(rect.center()),
        _ => None,
    });
    assert!(stage.send(&PEvent::PointerDown(icon.expect("the share icon on the profile"))));
    lay(&mut stage);
    assert_eq!(stage.errand(), [PDeed::Share("https://phiegg.com/phiogy/person/me".to_string())]);
}
