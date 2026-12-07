//! A room's talk and what a person keeps of it: what they wrote, the
//! marks they gave, what they pinned, what they searched for; kept in
//! a folder, and on a line that answers as Phiora does.

use appkit::pui::core::{PMark, PMode, PSize};
use appkit::pui::window::{PDeed, PStage};
use appkit::service::{PStore, PTable};
use appkit::theme::{PLook, PTheme};
use serde_json::{Value, json};

use super::exchange::line;
use super::{DESK, HAND, drawn, press, shown, staged};
use crate::data;
use crate::kept::Kept;
use crate::part::Way;
use crate::part::last::Stand;
use crate::phiora::Phiora;
use crate::site::Message;

/// A folder of the system's own for a test, empty.
fn folder(name: &str) -> PStore {
    let path = std::env::temp_dir().join(format!("phiogy-test-{name}-{}", std::process::id()));
    _ = std::fs::remove_dir_all(&path);
    PStore::at(&path.to_string_lossy())
}

/// The message of that id in the open room.
fn one(app: &crate::Phiogy, id: &str) -> Message {
    app.desk().said().into_iter().find(|one| one.id == id).unwrap_or_else(|| panic!("the message {id}"))
}

#[test]
fn what_a_person_writes_joins_the_room_s_talk_spelled_as_the_web_spells_it() {
    let (app, ..) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    assert_eq!(desk.said().len(), 3);
    // Nothing but spaces is nothing; words join the talk at once, by
    // the person, today, at an hour of the clock.
    assert!(!desk.write("   ") && desk.write("  Hello there "));
    let said = desk.said();
    let last = said.last().expect("it was said");
    assert_eq!((said.len(), last.by.as_str(), last.who.as_str(), last.day.as_str(), last.text.as_str()), (4, "You", "you", "Today", "Hello there"));
    assert!(last.id.starts_with('m') && last.at.len() == 5 && last.at.contains(':'), "{last:?}");
    // An answer names what it answers, once.
    *desk.now.answer.borrow_mut() = "d2".to_string();
    assert!(desk.write("Yes") && desk.write("And this answers nobody"));
    let said = desk.said();
    assert_eq!((said[4].reply.as_str(), said[5].reply.as_str()), ("d2", ""));
    // It is one document, under the room's name on the line, with the
    // web's own names in it; another room has none of it.
    let kept = desk.kept.get("sent");
    assert_eq!(kept["phiogy/lobby"].as_array().map(Vec::len), Some(3));
    assert_eq!((&kept["phiogy/lobby"][0]["by"], &kept["phiogy/lobby"][0]["text"], &kept["phiogy/lobby"][1]["reply"]), (&json!("you"), &json!("Hello there"), &json!("d2")));
    assert!(desk.show("lora"));
    assert!(desk.said().is_empty());
}

#[test]
fn marks_pins_and_a_search_are_the_site_s_with_the_person_s_own_over_them() {
    let (app, ..) = staged(DESK);
    let desk = app.desk();
    assert!(desk.show("lobby"));
    // A mark the site has counts the person once they give it; a like
    // where the site has none is theirs alone; either is taken back.
    let mark = |id: &str| desk.mark(&one(&app, id));
    assert_eq!(mark("d2"), [("thumb".to_string(), 3, false), ("heart".to_string(), 1, false)]);
    desk.give("d2", "heart");
    desk.give("d1", &desk.like());
    assert_eq!((mark("d2")[1].clone(), mark("d1")), (("heart".to_string(), 2, true), vec![("heart".to_string(), 1, true)]));
    desk.give("d1", "heart");
    assert!(mark("d1").is_empty());
    // What the site pinned can be unpinned, and another pinned.
    let pinned = |id: &str| desk.pinned(&one(&app, id));
    assert_eq!((pinned("d1"), pinned("d3")), (true, false));
    desk.pin(&one(&app, "d1"));
    desk.pin(&one(&app, "d3"));
    assert_eq!((pinned("d1"), pinned("d3")), (false, true));
    // A search holds the words of a message, or the name of who said it.
    let found = |find: &str| desk.sought(find).iter().map(|one| one.id.clone()).collect::<Vec<_>>();
    assert_eq!((found("Stand UP"), found("tavi"), found("nothing such"), found(" ").len()), (vec!["d2".to_string()], vec!["d1".to_string()], vec![], 3));
    // What waited in a room waits no more once it was opened.
    let (app, ..) = staged(DESK);
    assert_eq!(app.desk().waiting("lobby"), 2);
    assert!(app.desk().show("lobby"));
    assert_eq!((app.desk().waiting("lobby"), app.desk().kept.get("read")["phiogy/lobby"].clone()), (0, json!(true)));
}

#[test]
fn what_a_person_keeps_is_in_their_folder_and_there_the_next_time() {
    let store = folder("kept");
    let kept = Kept::open(Some(store.clone()), None);
    assert_eq!((kept.get("pin"), kept.at.clone()), (Value::Null, None));
    kept.put("pin", "phiogy/lobby/d3", json!(true));
    kept.set("sent", json!({ "phiogy/lobby": [{ "id": "m1", "text": "Hello" }] }));
    // One file, the documents by the names Phiora keeps them under.
    let word = PTable::read(data::KEEP);
    let file: Value = serde_json::from_str(&store.read(word.get("file")).expect("it was written")).expect("JSON");
    assert_eq!((&file["room-pin"]["phiogy/lobby/d3"], &file["room"]["phiogy/lobby"][0]["text"]), (&json!(true), &json!("Hello")));
    let again = Kept::open(Some(store), None);
    assert_eq!((again.flag("pin", "phiogy/lobby/d3"), again.flag("pin", "phiogy/lobby/d1")), (Some(true), None));
    // Kept nowhere, a document lasts as long as what holds it.
    let none = Kept::none();
    none.put("pin", "a", json!(true));
    assert_eq!(none.flag("pin", "a"), Some(true));
}

#[test]
fn step_23_with_phiora_answering_what_a_person_keeps_is_kept_there_under_their_session() {
    // The line answers who a page is and keeps their documents as
    // Phiora does: asked the same way.
    let line = line();
    let store = folder("phiora");
    let word = PTable::read(data::KEEP);
    let kept = Kept::open(Some(store.clone()), Some(Phiora::at(&line.at())));
    assert_eq!(kept.at, Some(line.at()));
    // The session it was given is kept, to be the same person again.
    let session = store.read(&Phiora::at(&line.at()).kept_as(&word)).expect("the session is kept");
    assert!(session.starts_with("phi_sid="), "{session}");
    kept.put("mark", "phiogy/lobby/d2/heart", json!(true));
    kept.settle();
    // The folder's own copy lost, the next time Phiora's is read: by
    // the same session.
    assert!(store.write(word.get("file"), "{}"));
    let again = Kept::open(Some(store.clone()), Some(Phiora::at(&line.at())));
    again.arrive();
    assert_eq!((again.flag("mark", "phiogy/lobby/d2/heart"), store.read(&Phiora::at(&line.at()).kept_as(&word))), (Some(true), Some(session)));
    // Another person has none of it; and with nobody answering the
    // folder is all there is.
    let other = Kept::open(Some(folder("other")), Some(Phiora::at(&line.at())));
    assert_eq!(other.flag("mark", "phiogy/lobby/d2/heart"), None);
    let alone = Kept::open(Some(folder("alone")), Some(Phiora::at("127.0.0.1:9")));
    assert_eq!(alone.at, None);
}

#[test]
fn a_test_phiora_keeps_its_session_apart_from_the_app_s_own_server() {
    // The user, 2026-11-28: a test window on this machine's Phiora (`--local`) had put its session in the place of
    // theirs on the app's server, so the next Phiogy opened signed out. Each Phiora's session has a file of its own.
    let word = PTable::read(data::KEEP);
    let own = Phiora::at(&crate::Phiogy::server("server.phiora")).kept_as(&word);
    let (here, there) = (Phiora::at("localhost:4300").kept_as(&word), Phiora::at("http://localhost:4391").kept_as(&word));
    assert_eq!(own, word.get("session"));
    assert!(here != own && there != own && here != there, "{own} {here} {there}");
    // One folder, two Phiora: the test one's session is kept, and the app's own server's is still there as it was.
    let store = folder("apart");
    assert!(store.write(&own, "phi_sid=theirs"));
    let line = line();
    let test = Kept::open(Some(store.clone()), Some(Phiora::at(&line.at())));
    assert_eq!(test.at, Some(line.at()));
    assert!(store.read(&Phiora::at(&line.at()).kept_as(&word)).is_some_and(|sid| sid.starts_with("phi_sid=")));
    assert_eq!(store.read(&own).as_deref(), Some("phi_sid=theirs"));
}

/// Go to a screen of the path, in a window of that size.
fn go(stage: &mut PStage, size: PSize, screen: &str) {
    assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)), "the path shows {screen}");
    stage.lay(size, PMode::of_width(size.width));
    stage.tick();
    stage.lay(size, PMode::of_width(size.width));
}

/// Something Lora says, as Phiora gives a room's rows: in what the
/// window heard of her room, without asking for it.
fn lora_says(app: &crate::Phiogy, text: &str, at: u64) {
    let row = json!({ "ref": format!("p{at}"), "ownerId": "lora", "text": text, "at": at });
    app.desk().kept.said.lock().expect("what was heard").entry("phiogy/lora".to_string()).or_default().push(row);
}

/// How many dots are drawn that say somebody is here now: round fills
/// as large as the theme's dot.
fn dots(stage: &PStage, look: &PLook) -> usize {
    let side = look.size(crate::part::here::DOT).unwrap_or_default();
    drawn(stage, look).iter().filter(|mark| matches!(mark, PMark::Fill { rect, .. } if (rect.size.width - side).abs() < 0.01 && (rect.size.height - side).abs() < 0.01)).count()
}

/// How many badges read so: that count drawn inside a fill as high as
/// the theme's badge.
fn badges(stage: &PStage, look: &PLook, count: &str) -> usize {
    let high = look.size("path.badge").unwrap_or_default().max(look.size("text.line").unwrap_or_default());
    let mark = drawn(stage, look);
    let on_badge = |index: usize, at: appkit::pui::core::PPoint| mark[..index].iter().any(|before| matches!(before, PMark::Fill { rect, .. } if (rect.size.height - high).abs() < 0.01 && rect.contains(at)));
    mark.iter().enumerate().filter(|(index, one)| matches!(one, PMark::Text { at, text, .. } if text == count && on_badge(*index, *at))).count()
}

#[test]
fn the_last_word_of_a_conversation_says_who_what_how_long_ago_and_how_it_stands() {
    let (app, ..) = staged(DESK);
    let desk = app.desk();
    // Nothing said with Lora yet; the lobby's last is the site's own,
    // mine, from today: it came from the room, so it is delivered.
    assert_eq!(desk.last("lora"), None);
    let last = desk.last("lobby").expect("the lobby's last word");
    assert_eq!((last.id.as_str(), last.mine, last.text.as_str(), last.at, last.day.as_str()), ("d3", true, "I will bring both versions.", None, "Today"));
    assert_eq!((desk.stand_of("lobby", &last), desk.ago(&last).as_str()), (Stand::Delivered, "Today"));
    // Two wait in the lobby, the site says: it waits, and it is the one
    // room that does.
    assert!(desk.waits("lobby") && !desk.waits("lora"));
    assert_eq!(desk.tally(), 1);
    // What Lora says now waits with her until her room is opened (the
    // person is in the lounge): unread, said just now, and the count
    // says two.
    assert!(desk.show("lounge"));
    let now = crate::hour::moment() as u64;
    lora_says(&app, "Are you coming to the show tonight, with the whole team?", now);
    let hers = desk.last("lora").expect("Lora's last word");
    assert_eq!((hers.mine, hers.who.as_str(), desk.stand_of("lora", &hers), desk.ago(&hers).as_str()), (false, "lora", Stand::Unread, "Now"));
    assert_eq!((desk.tally(), desk.when("lora", Some(&hers)).as_str()), (2, "Unread - Now"));
    // A row shows her first words only, cut at a word, as many letters
    // as the theme says.
    let glimpse = desk.glimpse(&hers.text);
    let cut = glimpse.strip_suffix("...").expect("cut short");
    assert!(hers.text.starts_with(cut) && hers.text.as_bytes()[cut.len()] == b' ' && cut.chars().count() <= desk.size("chat.glimpse") as usize, "{glimpse}");
    assert_eq!(desk.glimpse("Short"), "Short");
    // Her room opened, hers is opened, and only the lobby waits.
    assert!(desk.show("lora"));
    assert_eq!((desk.stand_of("lora", &hers), desk.waits("lora"), desk.tally()), (Stand::Opened, false, 1));
    // What I write is on its way until Phiora gives it back: sent, then
    // delivered. A picture alone is said to be one.
    assert!(desk.write("On my way"));
    let mine = desk.last("lora").expect("mine");
    assert_eq!((mine.mine, mine.text.as_str(), desk.stand_of("lora", &mine)), (true, "On my way", Stand::Sent));
    desk.kept.said.lock().expect("what was heard").entry("phiogy/lora".to_string()).or_default().push(json!({ "ref": mine.id, "ownerId": "you", "text": "On my way", "at": now + 1 }));
    assert_eq!(desk.stand_of("lora", &mine), Stand::Delivered);
    assert_eq!(desk.when("lora", None), "Nothing said yet");
    desk.kept.said.lock().expect("what was heard").entry("phiogy/lora".to_string()).or_default().push(json!({ "ref": "p9", "ownerId": "lora", "text": "", "at": crate::hour::moment() as u64 + 1000, "media": [{ "id": "m1" }] }));
    assert_eq!(desk.last("lora").map(|last| last.text), Some("Sent a picture".to_string()));
    // How long ago, in the theme's words.
    let ago = |since: u128| desk.ago(&crate::part::last::Last { at: Some(crate::hour::moment() - since), ..Default::default() });
    assert_eq!((ago(90_000), ago(3 * 3_600_000 + 1), ago(2 * 86_400_000)), ("1m".to_string(), "3h".to_string(), "2d".to_string()));
}

#[test]
fn the_direct_list_s_rows_say_the_last_word_and_who_is_here_and_the_home_counts_what_waits() {
    let (app, mut stage, look) = staged(HAND);
    let desk = app.desk();
    // The person is in the lounge; what Lora says waits in her room.
    assert!(desk.show("lounge"));
    lora_says(&app, "Are you coming to the show tonight, with the whole team?", crate::hour::moment() as u64);
    // The direct list: Lora's row says her first words, how it stands
    // and when; the dot at her picture says she is here.
    go(&mut stage, HAND, "inbox");
    let text = shown(&stage, &look);
    assert!(text.contains(&"Lora Vale".to_string()) && text.iter().any(|line| line.starts_with("Are you coming")) && text.contains(&"Unread - Now".to_string()), "{text:?}");
    assert_eq!(dots(&stage, &look), 1);
    // The people: a dot for everyone here (Lora, Tavi, Nina), none for
    // Milo, who is off.
    go(&mut stage, HAND, "people");
    assert_eq!(dots(&stage, &look), 3);
    // The home: the bell's badge and the foot's Rooms both count the
    // rooms where something waits: the lobby, and Lora's.
    go(&mut stage, HAND, "home");
    assert_eq!(badges(&stage, &look, "2"), 2);
    // Lora's opened, the lobby alone waits.
    assert!(desk.show("lora"));
    go(&mut stage, HAND, "home");
    assert_eq!((badges(&stage, &look, "1"), badges(&stage, &look, "2")), (2, 0));
}

#[test]
fn the_guide_s_unread_chip_keeps_the_rooms_where_something_waits() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    // Over the direct list, where nothing waits, the chip is Unread
    // alone; chosen, it says so over every room all the same.
    let text = shown(&stage, &look);
    assert!(text.contains(&"Unread".to_string()) && !text.iter().any(|line| line.starts_with("Unread ")), "{text:?}");
    assert!(desk.tabs().0.contains(&"unread".to_string()));
    assert!(press(&mut stage, &look, "Unread"));
    assert_eq!(desk.tabs().1, "unread");
    assert!(desk.unsifted() && shown(&stage, &look).contains(&"Nothing unread".to_string()));
    // Over Phiace it counts the lobby, where two wait, and keeps it,
    // leaving the lounge.
    assert!(desk.show("lounge"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(shown(&stage, &look).contains(&"Unread 1".to_string()));
    let kept: Vec<String> = desk.sifted().into_iter().flat_map(|(_, rung)| rung).map(|rung| rung.id).collect();
    assert_eq!(kept, ["lobby"]);
    // The lobby opened, nothing waits: the chip is Unread alone.
    assert!(desk.show("lobby"));
    stage.lay(DESK, PMode::of_width(DESK.width));
    let text = shown(&stage, &look);
    assert!(desk.unsifted() && text.contains(&"Unread".to_string()) && !text.contains(&"Unread 1".to_string()), "{text:?}");
}
