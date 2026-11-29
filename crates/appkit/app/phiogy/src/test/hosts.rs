//! The pages around the rooms, worked as a hand works them: the hosts
//! (joining one, making one), friends, and finding somebody to begin a
//! conversation with.

use appkit::pui::core::{PEvent, PMark, PMode, PPoint};
use appkit::pui::state::PState;
use appkit::pui::window::{PDeed, PStage};
use appkit::service::PTable;
use appkit::theme::PLook;
use serde_json::json;

use super::tools::{icon, typed};
use super::{DESK, drawn, part, rect, shown, staged};
use crate::{Phiogy, data};
use crate::part::bond::{ASKED, NONE, SENT, WITH};

/// The window on one of its pages, laid out.
fn on(page: &str) -> (Phiogy, PStage, std::rc::Rc<PLook>) {
    let (app, mut stage, look) = staged(DESK);
    assert!(app.desk().show(page), "{page}");
    stage.send(&PEvent::KeyUp(' '));
    stage.lay(DESK, PMode::of_width(DESK.width));
    (app, stage, look)
}

/// A press on the first line of words that reads so in a part.
fn press(stage: &mut PStage, look: &PLook, name: &str, wanted: &str) -> bool {
    let inside = rect(stage, name);
    let at = drawn(stage, look).iter().find_map(|mark| match mark {
        PMark::Text { at, text, .. } | PMark::Head { at, text, .. } if text == wanted && inside.contains(*at) => Some(at.plus(PPoint::new(2.0, 2.0))),
        _ => None,
    });
    let pressed = stage.send(&PEvent::PointerDown(at.unwrap_or_else(|| panic!("{wanted} in {name}"))));
    stage.lay(DESK, PMode::of_width(DESK.width));
    pressed
}

/// The places of the rail, by what each is called: all but the shop
/// the small site has open, which stands last.
fn rail(app: &Phiogy) -> Vec<String> {
    app.desk().rail().into_iter().map(|(label, _)| label).filter(|label| label != "Shop One").collect()
}

#[test]
fn step_25_the_hosts_are_cards_to_open_and_one_that_is_joined_stands_in_my_rail() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    assert!(stage.window.apply(&PDeed::Show("venue".to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(part(&stage), ["venue", "guide"]);
    // The kit's form: Create a host in its bar, then the person's hosts and
    // every host to join, each a card with how many people it has.
    let text = shown(&stage, &look);
    let word = |name: &str| desk.text.get(name).to_string();
    assert!([word("host.title"), word("host.make"), word("host.mine"), word("host.join"), "4,102 members".to_string(), "90 members".to_string()].iter().all(|line| text.contains(line)), "{text:?}");
    // A card opens the host in a drawer: joined there, it stands in the rail.
    assert_eq!(rail(&app), ["Direct", "Phiace", "Opal Atelier"]);
    assert!(press(&mut stage, &look, "venue", "The Swan Salon"));
    assert_eq!(stage.window.modal(), Some("host"));
    assert!(super::press(&mut stage, &look, &word("host.enter")));
    assert_eq!(rail(&app), ["Direct", "Phiace", "Opal Atelier", "The Swan Salon"]);
    assert_eq!(desk.kept.get("host")["phiogy/h_swan"], json!(true));
    // Joined, the drawer says Leave; left, it is gone from the rail.
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(super::press(&mut stage, &look, &word("host.leave")));
    assert_eq!(rail(&app), ["Direct", "Phiace", "Opal Atelier"]);
    assert!(stage.send(&PEvent::KeyDown(PEvent::ESCAPE)));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // The line searches them by name as it is typed.
    assert!(press(&mut stage, &look, "venue", &word("host.find")));
    typed(&mut stage, "swan");
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look);
    assert!(text.contains(&"90 members".to_string()) && !text.contains(&"4,102 members".to_string()), "{text:?}");
    (0..4).for_each(|_| _ = stage.send(&PEvent::KeyDown(PEvent::BACKSPACE)));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // Open, in the drawer, goes to its first room.
    assert!(press(&mut stage, &look, "venue", "The Swan Salon"));
    assert!(super::press(&mut stage, &look, &word("host.open")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!((desk.open.borrow().as_str(), part(&stage)), ("n_swan", vec!["title", "room", "status", "guide"]));
}

#[test]
fn step_26_i_make_a_host_in_its_drawer_with_its_steps_said_and_remove_it() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    assert!(stage.window.apply(&PDeed::Show("venue".to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // Create a host opens its drawer, the steps said in it.
    assert!(press(&mut stage, &look, "venue", &word("host.make")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(stage.window.modal(), Some("make"));
    let text = shown(&stage, &look);
    assert!(text.iter().any(|line| word("host.help.1").starts_with(line.as_str()) && line.len() > 10), "{text:?}");
    // Until it has a name, Create makes nothing.
    // Its starts are under its steps: the drawer is scrolled to them.
    let drawer = super::written(&stage, &look, &word("host.how")).expect("its steps");
    stage.send(&PEvent::Scroll(drawer, appkit::pui::core::PPoint::new(0.0, -600.0)));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(super::press(&mut stage, &look, "A club"));
    assert_eq!(stage.window.modal(), Some("make"));
    // Back up at its top, Create makes nothing without a name.
    stage.send(&PEvent::Scroll(drawer, appkit::pui::core::PPoint::new(0.0, 600.0)));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(super::press(&mut stage, &look, &word("host.made")));
    assert!(desk.made().is_empty());
    // Named, with a start chosen, it is made.
    assert!(super::press(&mut stage, &look, &word("host.name")));
    typed(&mut stage, "Studio Nine");
    assert!(super::press(&mut stage, &look, &word("host.made")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // Its rooms stand under their headings, and its first is opened.
    let made = desk.made();
    let room: Vec<(&str, &str, bool)> = made[0].plate.iter().map(|plate| (plate.label.as_str(), plate.head.as_str(), plate.voice)).collect();
    assert_eq!((made[0].label.as_str(), room), ("Studio Nine", vec![("welcome", "Text", false), ("news", "Text", false), ("Lounge", "Voice", true)]));
    let first = made[0].plate[0].id.clone();
    assert_eq!((desk.room(), part(&stage).contains(&"room"), stage.window.modal()), (first.clone(), true, None));
    assert_eq!(rail(&app).last().map(String::as_str), Some("Studio Nine"));
    // It is kept as the web keeps it, and can be written in.
    let kept = desk.kept.get("made");
    assert_eq!((&kept["phiogy"][0]["group"]["label"], &kept["phiogy"][0]["room"][format!("{}-2", made[0].id)]["kind"]), (&json!("Studio Nine"), &json!("voice")));
    assert!(desk.write("First") && desk.said().len() == 1);
    // Opened from Your hosts, it is removed from its drawer.
    assert!(stage.window.apply(&PDeed::Show("venue".to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(press(&mut stage, &look, "venue", "Studio Nine"));
    assert!(super::press(&mut stage, &look, &word("host.remove")));
    assert!(desk.made().is_empty() && !rail(&app).contains(&"Studio Nine".to_string()));
}

#[test]
fn step_27_friends_are_who_i_am_with_who_asked_and_whom_i_asked() {
    let (app, mut stage, look) = on("_friends");
    let desk = app.desk();
    assert!(part(&stage).contains(&"friend"));
    let word = |name: &str| desk.text.get(name).to_string();
    let tab = |name: &str, count: usize| format!("{} {count}", desk.text.get(name));
    // The direct list is led by friends, counting who asked, and by
    // the way to find anyone.
    let lead: Vec<(String, u64)> = desk.rail()[0].1.iter().take(2).map(|rung| (rung.id.clone(), rung.count)).collect();
    assert_eq!(lead, [("_friends".to_string(), 1), ("_people".to_string(), 0)]);
    // Here now: of my two friends the one who is about.
    let text = shown(&stage, &look);
    assert!([tab("friend.here", 1), tab("friend.all", 2), tab("friend.pending", 1), word("friend.add")].iter().all(|line| text.contains(line)), "{text:?}");
    assert!(press(&mut stage, &look, "friend", &tab("friend.all", 2)) && shown(&stage, &look).contains(&"Milo Brandt".to_string()));
    // Pending: who asked is accepted, and is a friend.
    assert!(press(&mut stage, &look, "friend", &tab("friend.pending", 1)));
    assert!(shown(&stage, &look).contains(&word("friend.asked")));
    let accept = icon(&stage, &look, "check").expect("the way to accept").center();
    assert!(stage.send(&PEvent::PointerDown(accept)));
    assert_eq!((desk.bond("tavi"), desk.bonded(ASKED).len(), desk.bonded(WITH).len()), (WITH.to_string(), 0, 3));
    assert!(shown(&stage, &look).contains(&word("friend.nothing")));
    // Add a friend: a search of everyone; asked, they wait.
    assert!(press(&mut stage, &look, "friend", &word("friend.add")));
    typed(&mut stage, "nina");
    let text = shown(&stage, &look);
    assert!(text.contains(&"Nina Valcourt".to_string()) && text.contains(&"@nina.v".to_string()) && !text.contains(&"Milo Brandt".to_string()), "{text:?}");
    let ask = icon(&stage, &look, "user-plus").expect("the way to ask").center();
    assert!(stage.send(&PEvent::PointerDown(ask)));
    assert_eq!(desk.bond("u_nina"), SENT);
    assert!(press(&mut stage, &look, "friend", &tab("friend.pending", 1)));
    let text = shown(&stage, &look);
    assert!(text.contains(&word("friend.yours")) && text.contains(&word("friend.waits")), "{text:?}");
    // Taken back, nothing is between us; what was said is kept.
    let back = icon(&stage, &look, "x").expect("the way to take it back").center();
    assert!(stage.send(&PEvent::PointerDown(back)));
    assert_eq!((desk.bond("u_nina"), desk.kept.get("friend")["phiogy"]["tavi"].clone()), (NONE.to_string(), json!("with")));
    // A press on a friend's line writes to them, in the room we have.
    assert!(press(&mut stage, &look, "friend", &tab("friend.all", 3)) && press(&mut stage, &look, "friend", "Lora Vale"));
    assert_eq!((desk.room(), part(&stage).contains(&"room")), ("lora".to_string(), true));
}

#[test]
fn step_28_finding_somebody_begins_a_conversation_that_stays_in_my_rail() {
    let (app, mut stage, look) = on("_people");
    let desk = app.desk();
    assert!(part(&stage).contains(&"people"));
    // Everyone but me, searched by name or handle.
    assert!(shown(&stage, &look).contains(&desk.text.fill("direct.count", "n", "4")));
    typed(&mut stage, "milo");
    let text = shown(&stage, &look);
    assert!(text.contains(&"@milo".to_string()) && !text.contains(&"@nina.v".to_string()), "{text:?}");
    // A press begins the conversation and goes to it: a room named
    // after them, which no file holds.
    assert!(press(&mut stage, &look, "people", "Milo Brandt"));
    assert_eq!((desk.open.borrow().as_str(), desk.begun()), ("dm-u_milo", vec!["u_milo".to_string()]));
    assert!(part(&stage).contains(&"room") && shown(&stage, &look).contains(&"Milo Brandt".to_string()));
    // It stands in the direct list from then on, and can be written in.
    let direct: Vec<String> = desk.rail()[0].1.iter().map(|rung| rung.id.clone()).collect();
    assert_eq!(direct, ["_friends", "_people", "lora", "notes", "dm-u_milo"]);
    assert!(desk.write("Hello Milo"));
    assert_eq!((desk.said().len(), desk.kept.get("sent")["phiogy/dm-u_milo"][0]["text"].clone()), (1, json!("Hello Milo")));
    // Somebody the site has a room with is written to there.
    assert_eq!(desk.direct_room("lora"), "lora");
}

/// Whether the words are on the window, whole or in the lines they wrap into.
fn said(stage: &PStage, look: &PLook, words: &str) -> bool {
    shown(stage, look).iter().any(|line| line.len() > 8 && words.starts_with(line.as_str()))
}
#[test]
fn step_26b_i_publish_a_club_and_a_pft_from_their_drawers_and_a_guest_is_told_why_not() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    assert!(stage.window.apply(&PDeed::Show("venue".to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // The hosts' bar offers both; the club's drawer says its steps.
    assert!(press(&mut stage, &look, "venue", &word("host.makeclub")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(stage.window.modal(), Some("newclub"));
    let text = shown(&stage, &look);
    assert!(text.iter().any(|line| word("newclub.help.1").starts_with(line.as_str()) && line.len() > 10), "{text:?}");
    // With no name, Publish says so; and with a name but no Phiora to
    // publish on (this window has none), it says that.
    assert!(super::press(&mut stage, &look, &word("newclub.publish")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(said(&stage, &look, &word("publish.name")), "{:?}", shown(&stage, &look));
    desk.shelf.set("newclub/name", "Test Club");
    desk.shelf.set("newclub/supply", "many");
    assert!(super::press(&mut stage, &look, &word("newclub.publish")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(said(&stage, &look, &word("publish.number")), "{:?}", shown(&stage, &look));
    desk.shelf.set("newclub/supply", "50");
    assert!(super::press(&mut stage, &look, &word("newclub.publish")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(said(&stage, &look, PTable::read(data::MAKE).get("say.nowhere")), "{:?}", shown(&stage, &look));
    // The PFT's drawer wants a number and a club of the person's own.
    assert!(stage.send(&PEvent::KeyDown(PEvent::ESCAPE)));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(press(&mut stage, &look, "venue", &word("host.makepft")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(stage.window.modal(), Some("newpft"));
    desk.shelf.set("newpft/name", "Test #1");
    desk.shelf.set("newpft/number", "1");
    assert!(super::press(&mut stage, &look, &word("newclub.publish")));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(said(&stage, &look, &word("publish.club")), "{:?}", shown(&stage, &look));
}

#[test]
fn a_host_opened_stands_beside_the_hosts_and_another_pressed_takes_its_place() {
    let (app, mut stage, look) = staged(DESK);
    assert!(stage.window.apply(&PDeed::Show("venue".to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let wide = rect(&stage, "venue").size.width;
    assert!(press(&mut stage, &look, "venue", "The Swan Salon"));
    let panel = stage.panel().expect("the host's drawer");
    // Docked: the hosts are laid out anew in the room left of it.
    let venue = rect(&stage, "venue");
    assert!(stage.docked() && venue.size.width < wide && venue.origin.x + venue.size.width <= panel.rect.origin.x, "{venue:?} {panel:?}");
    let named = |stage: &PStage| drawn(stage, &look).iter().filter_map(|mark| match mark {
        PMark::Head { at, text, .. } if panel.rect.contains(*at) => Some(text.clone()),
        _ => None,
    }).collect::<Vec<_>>();
    assert!(named(&stage).contains(&"The Swan Salon".to_string()), "{:?}", named(&stage));
    // Another host pressed beside it: the drawer shows that one.
    assert!(press(&mut stage, &look, "venue", "Opal Atelier"));
    assert_eq!(stage.window.modal(), Some("host"));
    assert!(named(&stage).contains(&"Opal Atelier".to_string()) && !named(&stage).contains(&"The Swan Salon".to_string()), "{:?}", named(&stage));
    assert!(app.desk().shelf.get("hosts/open").ends_with("opal"), "{}", app.desk().shelf.get("hosts/open"));
    // Another page is shown: the drawer, which was about the hosts, is put away.
    app.desk().wish.borrow_mut().push(PDeed::Show("shop".to_string()));
    stage.send(&PEvent::KeyUp(' '));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(stage.window.modal(), None);
}
