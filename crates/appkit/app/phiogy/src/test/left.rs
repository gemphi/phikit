//! Posting a picture from this disk, muting a person, and a theme: its
//! swatch on its card, and wearing it. And a friend's more menu
//! (`part/way/more.rs`): their profile shared and sent, a group begun
//! with them, parting from them.

use appkit::pui::core::{PAsset, PEvent, PFit, PMark, PMode};
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::PTheme;
use serde_json::json;

use super::tools::icon;
use super::way::{check, checked};
use super::{DESK, drawn, rect, shown, staged};
use crate::hosted::Hosted;
use crate::part::Desk;

/// A picture of the web's own, copied to a folder of the system's.
fn picture(name: &str) -> String {
    let from = Hosted::own().place("phiegg:worlds/w_brocade.png").expect("the web's picture");
    let to = std::env::temp_dir().join(format!("phiogy-test-{}-{name}", std::process::id()));
    std::fs::copy(from, &to).expect("it is copied");
    to.to_string_lossy().to_string()
}

#[test]
fn step_33_a_picture_of_this_disk_is_posted_in_a_room_and_opens_in_the_viewer() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    stage.send(&PEvent::KeyUp(' '));
    let path = picture("post.png");
    // What is no picture, and what is not there, is not posted.
    assert!(!desk.post(concat!(env!("CARGO_MANIFEST_DIR"), "/Cargo.toml")) && !desk.post("nowhere.png") && desk.said().len() == 3);
    assert!(desk.post(&path));
    // It is a message of its own, by me, its picture named by where
    // the file is, as the web names a picture by an address.
    let said = desk.said();
    let last = said.last().expect("it was said");
    let key = last.image.first().cloned().expect("its picture");
    assert!(last.who == "you" && last.text.is_empty() && key.starts_with("file:///") && !key.contains('\\'), "{last:?}");
    assert_eq!(desk.kept.get("sent")["phiogy/lobby"][0]["image"], json!([key.clone()]));
    // The file is found by that name, drawn in the stream, and is the
    // last of the room's pictures in the viewer.
    assert!(Hosted::own().load(&key).is_some());
    assert!(drawn(&stage, &look).iter().any(|mark| matches!(mark, PMark::Picture { name, fit: PFit::Cover, .. } if *name == key)));
    assert_eq!(desk.shot().last().map(|shot| (shot.key.clone(), shot.by.clone())), Some((key, "You".to_string())));
    // The control before Send asks the system for a file; what it
    // answers is told as a word, and posted.
    let post = icon(&stage, &look, "image-plus").expect("the control").center();
    assert!(stage.send(&PEvent::PointerDown(post)));
    assert_eq!(stage.errand(), [PDeed::Choose("post".to_string())]);
    assert!(stage.tell(&format!("post {}", picture("told.png"))) && desk.said().len() == 5);
}

#[test]
fn step_34_what_a_muted_person_said_is_not_shown_until_they_are_unmuted() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    stage.send(&PEvent::KeyUp(' '));
    let words = "The mark is drawn on the font now.".to_string();
    assert!(shown(&stage, &look).contains(&words));
    desk.mute("tavi");
    let text = shown(&stage, &look);
    assert!(text.contains(&desk.text.fill("stream.muted", "name", "Tavi Reyes")) && !text.contains(&words), "{text:?}");
    assert_eq!(desk.kept.get("quiet")["tavi"], json!(true));
    // On their profile the control says what a press does now.
    *desk.now.who.borrow_mut() = Some("tavi".to_string());
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look);
    assert!(text.contains(&desk.text.get("person.unmute").to_string()) && !text.contains(&desk.text.get("person.mute").to_string()));
    assert!(super::press(&mut stage, &look, desk.text.get("person.unmute")) && !desk.muted("tavi"));
    assert!(shown(&stage, &look).contains(&words));
}

/// The light of the window, as the look gives it now.
fn light(desk: &Desk) -> Option<appkit::pui::core::PColor> {
    desk.shade.color("shade.light")
}

#[test]
fn step_35_a_theme_shows_its_swatch_and_once_bought_is_worn_and_taken_off() {
    use crate::part::shop::{colour, hex};
    // A colour of the web's, as the window's theme writes one.
    assert_eq!((hex("#3B4657").as_deref(), hex("hsl(212 58% 55%)").as_deref(), hex("teal")), (Some("#3B4657"), Some("#4a88cf"), None));
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    let shop = desk.shop("s_one").expect("the shop");
    let theme = shop.product.iter().find(|thing| thing.wear).cloned().expect("a theme");
    let swatch = colour(&theme.swatch);
    assert_eq!(swatch.len(), 3);
    // Its card shows its colours, side by side.
    assert!(desk.show("s_one.theme"));
    stage.send(&PEvent::KeyUp(' '));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let filled = drawn(&stage, &look).iter().filter(|mark| matches!(mark, PMark::Fill { color, .. } if swatch.contains(color))).count();
    assert_eq!(filled, 3);
    // Bought, it can be put on: the window's light is its own colour.
    let plain = light(desk);
    desk.pick("s_one", &theme);
    assert!(desk.pay() && desk.stands("s_one", &theme) == "shop.wear" && light(desk) == plain);
    desk.pick("s_one", &theme);
    assert_eq!((desk.stands("s_one", &theme), light(desk), desk.worn().as_str()), ("shop.worn", Some(swatch[1]), "s_one/theme1"));
    assert!(shown(&stage, &look).contains(&desk.text.get("shop.worn").to_string()));
    // The same press takes it off again.
    desk.pick("s_one", &theme);
    assert_eq!((desk.stands("s_one", &theme), light(desk), desk.worn().as_str()), ("shop.wear", plain, ""));
}

/// A press on More on the profile beside the room: the icon drawn in
/// the room's part, never the title's.
fn more(stage: &mut PStage, look: &appkit::theme::PLook) -> bool {
    let inside = rect(stage, "room");
    let at = drawn(stage, look).into_iter().find_map(|mark| match mark {
        PMark::Icon { name, rect, .. } if name == "more" && inside.contains(rect.center()) => Some(rect.center()),
        _ => None,
    });
    let pressed = stage.send(&PEvent::PointerDown(at.expect("More on the profile")));
    stage.tick();
    stage.lay(DESK, PMode::of_width(DESK.width));
    pressed
}

#[test]
fn step_80_a_friend_s_more_menu_shares_their_profile_sends_it_begins_a_group_and_parts() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    assert!(desk.show("lobby"));
    stage.send(&PEvent::KeyUp(' '));
    // Their profile beside the room has More, which opens their menu: a
    // screen of the path about them, with what can be done.
    let profile = |stage: &mut PStage| {
        *desk.now.who.borrow_mut() = Some("lora".to_string());
        stage.lay(DESK, PMode::of_width(DESK.width));
    };
    profile(&mut stage);
    assert!(more(&mut stage, &look));
    let text = shown(&stage, &look);
    assert!([word("way.deed.share"), word("way.deed.send"), word("way.deed.group"), word("friend.remove"), "@lora".to_string()].iter().all(|line| text.contains(line)), "{text:?}");
    // Share profile: the picker, and their web address said in the room
    // of whoever is checked, which is then open.
    let link = "https://phiegg.com/phiogy/person/lora";
    assert!(super::press(&mut stage, &look, &word("way.deed.share")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(shown(&stage, &look).contains(&"Send to".to_string()) && checked(&stage, &look) == 0);
    assert!(check(&mut stage, &look, "Tavi Reyes") && super::press(&mut stage, &look, "Send"));
    stage.tick();
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!((desk.open.borrow().as_str(), desk.said().last().map(|one| one.text.clone())), ("dm-tavi", Some(link.to_string())));
    // Send profile to: their name, their handle and the address.
    profile(&mut stage);
    assert!(more(&mut stage, &look) && super::press(&mut stage, &look, &word("way.deed.send")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(check(&mut stage, &look, "Tavi Reyes") && super::press(&mut stage, &look, "Send"));
    stage.tick();
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(desk.said().last().map(|one| one.text.clone()), Some(format!("Lora Vale @lora - {link}")));
    // A new group with them: the chat picker, with them checked already.
    profile(&mut stage);
    assert!(more(&mut stage, &look) && super::press(&mut stage, &look, &word("way.deed.group")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(shown(&stage, &look).contains(&"New chat".to_string()) && checked(&stage, &look) == 1);
    assert!(stage.deed(&PDeed::Jump(0)));
    // Remove friend parts from them and goes back to the profile; the
    // menu then offers to ask them.
    profile(&mut stage);
    assert!(more(&mut stage, &look), "More after the group: {:?}", shown(&stage, &look));
    assert!(super::press(&mut stage, &look, &word("friend.remove")), "Remove friend: {:?}", shown(&stage, &look));
    stage.tick();
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(desk.bond("lora"), crate::part::bond::NONE);
    assert!(!shown(&stage, &look).contains(&word("way.deed.share")));
    assert!(more(&mut stage, &look));
    let text = shown(&stage, &look);
    assert!(text.contains(&word("friend.ask")) && !text.contains(&word("friend.remove")), "{text:?}");
}
