//! A room as the web's own config gives it: what was said in it, the
//! headings of the rail, and pages made of blocks.

use appkit::pui::core::{PEvent, PMark, PMode, PPoint, PSize};
use appkit::pui::window::PStage;
use appkit::theme::PLook;

use super::tools::typed;
use super::{DESK, HAND, drawn, part, rect, row, shown, site, staged};

/// How many message composers are drawn: one `send` icon stands at the
/// foot of each stream's field (`data/act.tsv`, `part/stream/lay.rs`).
fn composers(stage: &PStage, look: &PLook) -> usize {
    drawn(stage, look).iter().filter(|mark| matches!(mark, PMark::Icon { name, .. } if name == "send")).count()
}

#[test]
fn a_thread_left_open_closes_when_another_room_opens_so_a_dm_has_one_composer() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // A room of its own shows the one composer at the stream's foot.
    assert_eq!(composers(&stage, &look), 1, "the room's own composer");
    // A thread is opened beside it: it has a second composer, its own
    // (part/stream/thread.rs).
    let (_, lobby) = desk.site.plate("lobby").expect("the lobby");
    *desk.now.thread.borrow_mut() = Some(lobby.message[0].id.clone());
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(composers(&stage, &look), 2, "the room's and the open thread's");
    // Opening another room - here a plain direct one - closes the thread
    // the room left behind: it never stands beside the new room, so the
    // direct room shows exactly one composer, not two (desk bug, 7 Dec 2026).
    assert!(desk.show("lora"));
    assert!(desk.now.thread.borrow().is_none(), "the thread left behind is closed");
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert_eq!(composers(&stage, &look), 1, "a direct room has one composer");
}

#[test]
fn the_site_reads_what_was_said_the_headings_and_the_pages() {
    let site = site();
    let (_, lobby) = site.plate("lobby").expect("the lobby");
    assert_eq!((lobby.head.as_str(), lobby.unread, lobby.message.len()), ("Text", 2, 3));
    assert_eq!(site.plate("lounge").map(|(_, plate)| plate.head.as_str()), Some("Voice"));
    assert_eq!(site.plate("lora").map(|(_, plate)| plate.head.as_str()), Some(""));
    // A message: who by name, when, its words, pictures, marks, what it
    // answers, and whether it is pinned.
    let (first, second) = (&lobby.message[0], &lobby.message[1]);
    assert_eq!((first.by.as_str(), first.day.as_str(), first.at.as_str(), first.pin), ("Tavi Reyes", "Yesterday", "21:15", true));
    assert_eq!(first.image, ["phiegg:worlds/w_brocade.png"]);
    assert_eq!((second.reply.as_str(), &second.mark), ("d1", &vec![("thumb".to_string(), 3), ("heart".to_string(), 1)]));
    // The pages: each with its blocks; a room with no page is its own.
    let kind = |page: &str| site.block(page).iter().map(|block| (block.kind.clone(), block.room.clone())).collect::<Vec<_>>();
    assert_eq!(kind("notes"), [("chat".to_string(), "lobby".to_string()), ("poll".to_string(), String::new())]);
    assert_eq!(kind("lounge"), [("chat".to_string(), "lounge".to_string())]);
    assert_eq!(site.view.len(), 3);
}

#[test]
fn step_12_a_room_shows_what_was_said_in_it_the_newest_at_its_foot() {
    let (app, stage, look) = staged(DESK);
    assert!(app.desk().show("lobby"));
    let text = shown(&stage, &look);
    let at = |wanted: &str| text.iter().position(|line| line == wanted).unwrap_or_else(|| panic!("{wanted} in {text:?}"));
    // Each day is named, then who said what and when, the oldest first.
    assert!(at("Yesterday") < at("The mark is drawn on the font now.") && at("The mark is drawn on the font now.") < at("Today"));
    assert!(at("Today") < at("Good. Show it at the stand up.") && at("Good. Show it at the stand up.") < at("I will bring both versions."));
    // The day heads its messages, each of which says its time at its foot.
    assert!(text.contains(&"Tavi Reyes".to_string()) && text.contains(&"21:15".to_string()) && text.contains(&"You".to_string()));
    // Whom a message answers, how that began; its marks with their
    // counts. (Its pictures are drawn: `picture.rs`.)
    assert!(text.contains(&"Tavi Reyes: The mark is drawn on the font now.".to_string()), "{text:?}");
    assert!(text.contains(&"3".to_string()) && text.contains(&"1".to_string()));
    // A room nothing was said in says so.
    assert!(app.desk().show("lora"));
    assert!(shown(&stage, &look).contains(&app.desk().text.get("stream.none").to_string()));
}

#[test]
fn at_a_desk_the_people_stand_beside_what_was_said_and_in_a_hand_the_room_is_its_messages() {
    let place = |stage: &PStage, look: &PLook, wanted: &str| super::drawn(stage, look).iter().find_map(|mark| match mark {
        appkit::pui::core::PMark::Text { at, text, .. } | appkit::pui::core::PMark::Head { at, text, .. } if text == wanted => Some(*at),
        _ => None,
    });
    let (app, stage, look) = staged(DESK);
    assert!(app.desk().show("lobby"));
    let (said, people) = (place(&stage, &look, "I will bring both versions.").expect("the stream"), place(&stage, &look, "On the line").expect("the people"));
    let room = rect(&stage, "room");
    assert!(room.contains(said) && room.contains(people) && people.x > said.x + 200.0, "{said:?} {people:?}");
    // In a hand, as the web is on a phone (28-29 November 2026): no column
    // of people over the stream; a person opens from their face.
    let (app, stage, look) = staged(HAND);
    assert!(app.desk().show("lobby"));
    assert!(part(&stage).contains(&"room") && place(&stage, &look, "On the line").is_none(), "{:?}", part(&stage));
}

#[test]
fn a_long_room_is_scrolled_with_the_wheel_from_its_foot() {
    let (app, mut stage, look) = staged(DESK);
    // A window too low for the three messages.
    let low = PSize { width: 1040.0, height: 260.0 };
    assert!(app.desk().show("lobby"));
    stage.lay(low, PMode::of_width(low.width));
    // It opens at its foot: the newest is there. The wheel goes back.
    let _ = shown(&stage, &look);
    let at = rect(&stage, "room").origin.plus(PPoint::new(100.0, 40.0));
    assert!(stage.send(&PEvent::Scroll(at, PPoint::new(0.0, 60.0))));
    assert!(part(&stage).contains(&"room"));
}

#[test]
fn step_13_the_rail_is_the_web_s_own_with_its_headings_and_a_page_is_its_blocks() {
    let (app, mut stage, look) = staged(DESK);
    assert!(app.desk().visit("phiace"));
    let text = shown(&stage, &look);
    // The guide's lines are the last of those words: the room's title
    // names its place and room too.
    let at = |wanted: &str| text.iter().rposition(|line| line == wanted).unwrap_or_else(|| panic!("{wanted} in {text:?}"));
    // Under a place its headings, each over its rooms.
    assert!(at("Phiace") < at("Text") && at("Text") < at("lobby") && at("lobby") < at("Voice") && at("Voice") < at("Lounge"));
    // The page `notes` is of the direct list: back there to open it.
    assert!(app.desk().show("lora"));
    // A page that is not a room of its own opens what its block names;
    // a block of a kind not drawn yet is named, not left out silently.
    assert!(row(&mut stage, &look, "notes"));
    assert_eq!((app.desk().open.borrow().as_str(), app.desk().room().as_str()), ("notes", "lobby"));
    let text = shown(&stage, &look);
    assert!(text.contains(&"I will bring both versions.".to_string()));
    assert!(text.contains(&"This page has a block this window does not draw yet: poll".to_string()), "{text:?}");
    // Its line is the room's it shows.
    assert_eq!(app.desk().key(&app.desk().room()), "phiogy/lobby");
}

#[test]
fn how_many_wait_in_a_room_stands_on_a_ground_of_its_own_in_the_rail() {
    // The lobby has two that wait: its row of the rail says so at its
    // end, on a figure's ground, and what the row is called does not.
    let (app, stage, look) = staged(DESK);
    // The lobby's place, by its other room, so the lobby stays unread.
    assert!(app.desk().show("lounge"));
    assert!(super::grounded(&stage, &look, "2") && !super::grounded(&stage, &look, "lobby"));
}

#[test]
fn the_people_s_column_is_dragged_wider_from_its_edge_and_keeps_its_width() {
    let (app, mut stage, _) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // At a desk the people stand beside the stream, and their edge is
    // where the window shows the resize cursor.
    // The bar's menu's comes first, the room's own after it.
    let edge = stage.edge();
    let [_, grip] = edge.as_slice() else { panic!("{edge:?}") };
    let from = grip.center();
    assert!(stage.send(&PEvent::PointerDown(from)));
    // Dragged a long way left, past the room's own place: the stage brings
    // every move to the room while it holds the edge, and the column grows
    // no wider than the theme lets it.
    assert!(stage.send(&PEvent::PointerMove(PPoint::new(from.x - 80.0, from.y))));
    assert!(stage.send(&PEvent::PointerUp(PPoint::new(from.x - 80.0, from.y))));
    let kept: f32 = desk.choice.get("width/room.side").parse().expect("the width is kept");
    assert_eq!(kept, desk.size("room.side") + 80.0);
    let moved = stage.edge()[1].center().x;
    assert!((moved - (from.x - 80.0)).abs() < 1.0, "{moved} {}", from.x);
    // Let go, a move goes where the pointer is again.
    assert!(!stage.send(&PEvent::PointerMove(PPoint::new(2000.0, 2000.0))));
}

#[test]
fn the_guide_is_dragged_wider_from_its_edge_and_the_app_keeps_its_width() {
    let (app, mut stage, _) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // The bar's menu is the window's own: its edge is the first of the
    // window's edges, at its right.
    let first = stage.edge()[0];
    let from = first.center();
    assert!(stage.send(&PEvent::PointerDown(from)));
    assert!(stage.send(&PEvent::PointerMove(PPoint::new(from.x + 60.0, from.y))));
    assert!(stage.send(&PEvent::PointerUp(PPoint::new(from.x + 60.0, from.y))));
    // The window told the app to keep it, and the app did, among the
    // person's choices: the next window opens with the menu as wide.
    let kept: f32 = desk.choice.get(appkit::pui::window::MENU_WIDTH).parse().expect("kept");
    assert_eq!(kept, desk.size("activity.width") + 60.0);
    assert!((stage.edge()[0].center().x - (from.x + 60.0)).abs() < 1.0);
    assert_eq!(appkit::pui::PApp::activity(&app).width, Some(kept as u32));
}

#[test]
fn a_message_pressed_opens_its_thread_beside_the_room_with_a_field_of_its_own() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let (_, lobby) = desk.site.plate("lobby").expect("the lobby");
    let (first, second) = (lobby.message[0].clone(), lobby.message[1].clone());
    assert_eq!(second.reply, first.id);
    // A press on the answer opens the thread it stands in: the one of the
    // message it answers, in the people's place.
    let begins: String = second.text.chars().take(12).collect();
    let at = drawn(&stage, &look).into_iter().filter_map(|mark| match mark {
        PMark::Text { at, text, .. } if text.starts_with(&begins) => Some(at.plus(PPoint::new(2.0, 2.0))),
        _ => None,
    });
    let at = at.last().expect("the answer is drawn");
    assert!(stage.send(&PEvent::PointerDown(at)));
    assert_eq!(desk.now.thread.borrow().clone(), Some(first.id.clone()));
    let ids: Vec<String> = desk.thread(&first.id).into_iter().map(|one| one.id).collect();
    assert!(ids.starts_with(&[first.id.clone(), second.id.clone()]) && ids.len() < lobby.message.len(), "{ids:?}");
    // Its field says it answers the thread.
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look).join(" ");
    assert!(text.contains(&desk.text.fill("stream.thread", "thread", &first.by)), "{text:?}");
    // What is written there answers what began the thread.
    typed(&mut stage, "Same here");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    assert!(desk.thread(&first.id).iter().any(|one| one.text == "Same here" && one.reply == first.id));
    // Escape closes it, and the people stand there again.
    assert!(stage.send(&PEvent::KeyDown(PEvent::ESCAPE)));
    assert!(desk.now.thread.borrow().is_none());
}
