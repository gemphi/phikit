//! The path's lists that are the site's own (`part/way/record.rs`): its
//! hosts, its people and the person's conversations stand where the
//! table has stand-ins, and a press opens the thing itself; and what is
//! new (`part/notice.rs`), counted on the You place until it is looked at.

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode, PPoint};
use appkit::pui::window::{PDeed, PStage};

use super::{HAND, drawn, press, shown, staged};
use crate::part::Way;
use crate::part::bond::{ASKED, NONE, SENT};

/// Go to a screen of the path, in a hand, and lay it again: the one
/// shown already is laid again as it is (the first page of the trail
/// stays, and is not put on it twice).
fn go(stage: &mut PStage, screen: &str) {
    let (jumped, stepped) = (stage.deed(&PDeed::Jump(0)), stage.deed(&Way::step(screen)));
    let there = stage.window.trail().top().is_some_and(|step| step.id == screen);
    assert!(jumped | stepped | there, "the path shows {screen}: {:?}", stage.window.trail().step());
    stage.lay(HAND, PMode::of_width(HAND.width));
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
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

/// A press on a line of text, and the screen it leads to laid.
fn pressed(stage: &mut PStage, look: &appkit::theme::PLook, text: &str) {
    assert!(press(stage, look, text), "{text} is pressed");
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

/// A press on the chevron at the end of the line that reads so (a
/// setting's name goes nowhere itself; its `›` does), and the screen it
/// leads to laid.
fn pressed_row(stage: &mut PStage, look: &appkit::theme::PLook, text: &str) {
    let at = |mark: &PMark| match mark {
        PMark::Text { at, .. } => Some(*at),
        _ => None,
    };
    let mark = drawn(stage, look);
    let named = mark.iter().find(|mark| matches!(mark, PMark::Text { text: line, .. } if line == text)).and_then(at).expect("the row is drawn");
    let chevron = mark.iter().filter(|mark| matches!(mark, PMark::Text { text, .. } if text == "›")).filter_map(at);
    let chevron = chevron.min_by(|one, other| (one.y - named.y).abs().total_cmp(&(other.y - named.y).abs())).expect("the row has a chevron");
    assert!(stage.send(&PEvent::PointerDown(chevron.plus(PPoint::new(2.0, 2.0)))), "{text} is pressed");
    stage.tick();
    stage.lay(HAND, PMode::of_width(HAND.width));
}

#[test]
fn step_78_what_is_new_is_listed_counted_on_you_and_seen_once_looked_at() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    let has = |stage: &PStage, text: &str| shown(stage, &look).contains(&text.to_string());
    // On the small site two things are new: Tavi asked to be my friend,
    // and the lobby has two messages waiting. The You place counts them.
    go(&mut stage, "home");
    assert!(has(&stage, "2"), "the You place wears the count: {:?}", shown(&stage, &look));
    // So does the profile's Notifications row.
    go(&mut stage, "profile");
    assert!(has(&stage, "2") && has(&stage, "Notifications"), "{:?}", shown(&stage, &look));
    // Opening them lists each, newest first, and none of the table's
    // stand-ins; nothing says all is caught up.
    pressed_row(&mut stage, &look, "Notifications");
    let text = shown(&stage, &look);
    assert!(text.contains(&"Tavi Reyes".to_string()) && text.contains(&word("notice.asked")), "{text:?}");
    let lobby = desk.notice().into_iter().find(|one| one.room == "lobby").map(|one| one.name).expect("the lobby waits");
    assert!(lobby.starts_with("lobby") && text.contains(&lobby) && text.contains(&desk.text.fill("notice.unread", "n", "2")), "{lobby} in {text:?}");
    assert!(!text.contains(&"Nova Gitt liked your post".to_string()) && !text.contains(&word("notice.caught")), "{text:?}");
    let notice = desk.notice();
    assert!(notice.len() == 2 && notice.windows(2).all(|pair| pair[0].at >= pair[1].at), "newest first: {notice:?}");
    // Looked at: nothing is new, and the You place wears no count.
    assert_eq!(desk.unseen(), 0);
    go(&mut stage, "home");
    assert!(!has(&stage, "2"), "seen: {:?}", shown(&stage, &look));
    // Somebody else asks: that one is new, and counted.
    desk.bind("u_nina", ASKED);
    go(&mut stage, "home");
    assert!(has(&stage, "1") && desk.unseen() == 1, "{:?}", shown(&stage, &look));
    // A request answered is new too: Milo is a friend on the site, and
    // I said I asked him, so he accepted.
    desk.bind("u_milo", SENT);
    assert!(desk.notice().iter().any(|one| one.name == "Milo Brandt" && one.note == word("notice.accepted")), "{:?}", desk.notice());
    // A notice about a room opens the room itself, under the path; what
    // waited there waits no more.
    go(&mut stage, "notices");
    pressed(&mut stage, &look, &lobby);
    assert_eq!(*desk.open.borrow(), "lobby");
    assert!(desk.notice().iter().all(|one| one.room != "lobby"), "{:?}", desk.notice());
    // One about a person goes on to the people.
    go(&mut stage, "notices");
    pressed(&mut stage, &look, "Tavi Reyes");
    let text = shown(&stage, &look);
    assert!(text.contains(&"People".to_string()) && text.contains(&"Tavi Reyes".to_string()), "{text:?}");
    // Nothing new at all: the screen says so, in the app's words.
    desk.bind("tavi", NONE);
    desk.bind("u_nina", NONE);
    desk.bind("u_milo", NONE);
    go(&mut stage, "notices");
    let text = shown(&stage, &look);
    assert!(text.contains(&word("notice.caught")) && text.contains(&word("notice.coming")), "{text:?}");
    assert!(desk.notice().is_empty() && desk.unseen() == 0);
}

#[cfg(not(target_family = "wasm"))]
#[test]
fn step_78_a_call_that_rang_and_was_not_joined_is_a_notice_of_its_room() {
    use super::{DESK, joining, opened};
    use crate::board::lock;
    use crate::system::{leave, post};
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    // A page opens the room I am in and joins its call: it rings here.
    let page = opened(&mut lock(&desk.board), "phiogy/lora", "peer-aaaaaaaa", 1);
    post(&mut lock(&desk.board), "phiogy/lora", "guest_1", &joining("peer-aaaaaaaa", true)).unwrap();
    stage.tick();
    assert!(desk.ringing().is_some());
    // The page goes away before I join: the call was missed, and is new.
    leave::close(&mut lock(&desk.board), page);
    stage.tick();
    let notice = desk.notice();
    assert!(notice.iter().any(|one| one.room == "lora" && one.note == desk.text.fill("notice.missed", "who", "Guest")), "{notice:?}");
    assert!(desk.history().iter().any(|past| past.missed && past.room == "lora" && past.people == ["Guest"]));
    // A frame later it is not missed twice.
    stage.tick();
    assert_eq!(desk.history().iter().filter(|past| past.missed).count(), 1);
    // It is listed with the room's name.
    go(&mut stage, "notices");
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look);
    assert!(text.contains(&desk.text.fill("notice.missed", "who", "Guest")), "{text:?}");
    // The count is of it too, with what else is new on the site.
    assert!(desk.unseen() == desk.notice().len() && desk.unseen() >= 1);
    desk.looked();
    assert_eq!(desk.unseen(), 0);
}
