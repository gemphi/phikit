//! The path's lists that are the site's own (`part/way/record.rs`): its
//! hosts, its people and the person's conversations stand where the
//! table has stand-ins, and a press opens the thing itself. And the
//! new-chat picker (`part/way/pick.rs`): a room with one person, a
//! named group with several (`part/group.rs`), a call begun there.

use std::rc::Rc;

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode};
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::PLook;
use serde_json::json;

use super::tools::typed;
use super::{HAND, drawn, press, shown, site, staged, written};
use crate::Phiogy;
use crate::part::Way;

/// Go to a screen of the path, in a hand.
fn go(stage: &mut PStage, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    stage.lay(HAND, PMode::of_width(HAND.width));
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

/// A frame passes and the window is laid out again: what a press
/// wished for is done.
fn settled(stage: &mut PStage) {
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

/// The two icons a line of the picker ends in: not checked, and checked.
const CIRCLE: &str = "circle";
const CHECKED: &str = "check-circle";

/// A press on the check at the end of the line of that name: the one
/// of the two icons drawn at the line's height.
pub(super) fn check(stage: &mut PStage, look: &PLook, name: &str) -> bool {
    let line = written(stage, look, name).expect("the line");
    let at = drawn(stage, look).into_iter().find_map(|mark| match mark {
        PMark::Icon { name, rect, .. } if (name == CIRCLE || name == CHECKED) && (rect.center().y - line.y).abs() < rect.size.height * 1.5 => Some(rect.center()),
        _ => None,
    });
    let pressed = stage.send(&PEvent::PointerDown(at.unwrap_or_else(|| panic!("the check of {name}"))));
    stage.lay(HAND, PMode::of_width(HAND.width));
    pressed
}

/// How many lines are checked.
pub(super) fn checked(stage: &PStage, look: &PLook) -> usize {
    drawn(stage, look).iter().filter(|mark| matches!(mark, PMark::Icon { name, .. } if name == CHECKED)).count()
}

#[test]
fn the_hosts_the_people_and_the_conversations_are_the_site_s_own() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    let site = &desk.site;
    // Hosts: every host of the site with its members, none of the table's.
    go(&mut stage, "hosts");
    let text = shown(&stage, &look);
    let host = site.venue.iter().find(|venue| venue.plate.iter().any(|plate| plate.with.is_empty())).expect("the site has a host");
    assert!(text.contains(&host.label) && text.contains(&desk.text.fill("way.members", "n", &host.count.to_string())), "{text:?}");
    assert!(!text.contains(&"Spark Show".to_string()), "no stand-in of the table's: {text:?}");
    // People: everyone but the person; Add asks them, and the row says so.
    go(&mut stage, "people");
    let other = site.member.iter().find(|member| member.id != site.me && desk.bond(&member.id) == crate::part::bond::NONE).expect("somebody the person does not know yet");
    let text = shown(&stage, &look);
    assert!(text.contains(&other.name) && !text.contains(&"Mina Okoro".to_string()), "{text:?}");
    let mine = site.member(&site.me).map(|me| me.name.clone()).unwrap_or_default();
    assert!(!text.contains(&mine), "never the person themself: {text:?}");
    // Add takes the one step the person's standing with them allows
    // (ask, take back, accept): how they stand is not what it was.
    let stand = || site.member.iter().filter(|member| member.id != site.me).map(|member| desk.bond(&member.id)).collect::<Vec<_>>();
    let before = stand();
    assert!(press(&mut stage, &look, "Add"));
    let after = stand();
    assert_eq!(before.iter().zip(&after).filter(|(was, is)| was != is).count(), 1, "one person's standing changed: {before:?} {after:?}");
    // A host opened is the host itself: the path's pages go, and its first room is open.
    go(&mut stage, "hosts");
    let room = host.plate.first().map(|plate| plate.id.clone()).unwrap_or_default();
    assert!(press(&mut stage, &look, "Open"));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let opened = site.venue.iter().filter(|venue| venue.plate.iter().any(|plate| plate.with.is_empty())).filter_map(|venue| venue.plate.first()).any(|plate| plate.id == *desk.open.borrow());
    assert!(opened, "a host's first room is open: {} (the first host's is {room})", desk.open.borrow());
}

#[test]
fn step_78_the_new_chat_picker_opens_a_room_with_one_person_or_a_named_group_with_several() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    go(&mut stage, "newchat");
    // Everyone but me, those I have a conversation with first; none of
    // the table's stand-ins; nothing checked yet.
    let text = shown(&stage, &look);
    assert!(["Lora Vale", "Tavi Reyes", "Nina Valcourt", "Milo Brandt"].iter().all(|name| text.contains(&name.to_string())) && !text.contains(&"Nova Gitt".to_string()), "{text:?}");
    assert!(text.iter().position(|line| line == "Lora Vale") < text.iter().position(|line| line == "Milo Brandt"));
    assert_eq!(checked(&stage, &look), 0);
    // To: sifts them by name or handle as it is typed.
    assert!(press(&mut stage, &look, "To:"));
    typed(&mut stage, "tav");
    stage.lay(HAND, PMode::of_width(HAND.width));
    let text = shown(&stage, &look);
    assert!(text.contains(&"Tavi Reyes".to_string()) && !text.contains(&"Nina Valcourt".to_string()), "{text:?}");
    // Chat with nobody checked opens nothing, and says so.
    let before = desk.open.borrow().clone();
    assert!(press(&mut stage, &look, "Chat"));
    settled(&mut stage);
    assert!(shown(&stage, &look).contains(&word("way.nobody")) && *desk.open.borrow() == before);
    // One checked, Chat opens the room with them, and the path goes.
    assert!(check(&mut stage, &look, "Tavi Reyes"));
    assert_eq!(checked(&stage, &look), 1);
    assert!(press(&mut stage, &look, "Chat"));
    settled(&mut stage);
    assert_eq!((desk.open.borrow().as_str(), desk.begun()), ("dm-tavi", vec!["tavi".to_string()]));
    assert!(desk.group().is_empty() && !shown(&stage, &look).contains(&"New chat".to_string()));
    // Two checked, the group's name is asked for, which was not before;
    // unnamed, no group is made.
    go(&mut stage, "newchat");
    assert!(press(&mut stage, &look, "tav"));
    (0..3).for_each(|_| _ = stage.send(&PEvent::KeyDown(PEvent::BACKSPACE)));
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert!(!shown(&stage, &look).contains(&"Group name".to_string()) && checked(&stage, &look) == 0);
    assert!(check(&mut stage, &look, "Lora Vale") && check(&mut stage, &look, "Nina Valcourt"));
    assert!(shown(&stage, &look).contains(&"Group name".to_string()) && checked(&stage, &look) == 2);
    assert!(press(&mut stage, &look, "Chat"));
    settled(&mut stage);
    assert!(shown(&stage, &look).contains(&word("way.unnamed")) && desk.group().is_empty());
    // Named, Chat makes the group and opens it: a room of its own with
    // its people, never a host; in the direct list, written in, kept.
    assert!(press(&mut stage, &look, "Group name"));
    typed(&mut stage, "Show crew");
    assert!(press(&mut stage, &look, "Chat"));
    settled(&mut stage);
    let group = desk.group();
    assert_eq!(group.len(), 1);
    assert_eq!((group[0].name.as_str(), group[0].member.clone()), ("Show crew", vec!["you".to_string(), "lora".to_string(), "u_nina".to_string()]));
    assert!(group[0].id.starts_with("gr-") && *desk.open.borrow() == group[0].id && desk.made().is_empty(), "{:?} {}", group, desk.open.borrow());
    assert_eq!(desk.plate(&group[0].id).map(|plate| (plate.label, plate.member.len(), plate.with)), Some(("Show crew".to_string(), 3, String::new())));
    assert_eq!(desk.rail()[0].1.last().map(|rung| rung.id.clone()), Some(group[0].id.clone()));
    assert!(desk.write("Hello crew") && desk.said().len() == 1);
    assert_eq!(desk.kept.get("group")["phiogy"][0]["label"], json!("Show crew"));
    // The conversations list it, with how many people it has.
    go(&mut stage, "inbox");
    let text = shown(&stage, &look);
    assert!(text.contains(&"Show crew".to_string()) && text.contains(&desk.text.fill("way.group", "n", "3")), "{text:?}");
}

#[cfg(not(target_family = "wasm"))]
#[test]
fn step_79_a_new_call_opens_the_room_and_begins_the_call_there() {
    use std::sync::Arc;
    let board = Phiogy::board();
    let line = super::exchange::line_on(Arc::clone(&board));
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Arc::clone(&board), Ok(line.at()), None);
    let mut stage = app.stage();
    stage.lay(HAND, PMode::of_width(HAND.width));
    let desk = app.desk();
    go(&mut stage, "newcall");
    // The chat picker is a press away, and the checks go between them.
    assert!(check(&mut stage, &look, "Lora Vale"));
    assert!(super::tools::tool(&mut stage, &look, "message-circle"));
    settled(&mut stage);
    assert!(shown(&stage, &look).contains(&"New chat".to_string()) && checked(&stage, &look) == 1);
    assert!(super::tools::tool(&mut stage, &look, "phone"));
    settled(&mut stage);
    assert!(shown(&stage, &look).contains(&"New call".to_string()) && checked(&stage, &look) == 1);
    // Call opens the room with them and begins the call there.
    assert!(press(&mut stage, &look, "Call"));
    settled(&mut stage);
    assert_eq!(desk.open.borrow().as_str(), "lora");
    super::peer::until("this window is in the call", || desk.calling().is_some_and(|seen| seen.joined));
}

