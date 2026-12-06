//! A room's talk and what a person keeps of it: what they wrote, the
//! marks they gave, what they pinned, what they searched for; kept in
//! a folder, and on a line that answers as Phiora does.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpListener;
use std::rc::Rc;
use std::sync::{Arc, Mutex};

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode, PPoint, PSize};
use appkit::pui::window::PStage;
use appkit::service::{PStore, PTable};
use appkit::theme::PLook;
use serde_json::{Value, json};

use super::exchange::line;
use super::{AT, DESK, HAND, drawn, said, shown, site, staged};
use crate::Phiogy;
use crate::part::signin::SIGNIN;
use crate::data;
use crate::kept::Kept;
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

/// Who Phiora says the person is: a guest, or somebody with a handle.
const GUEST: &str = r#"{"id":"guest_1","name":"Guest","handle":null,"guest":true,"canDemo":false}"#;
const NOOR: &str = r#"{"id":"u_noor","name":"Noor Hale","handle":"noor.hale","guest":false,"canDemo":false}"#;

/// Something that answers as Phiora does for one person, and keeps each
/// thing asked of a room (`POST /room/...`) with what it was sent. Where
/// it listens, and what came.
fn phiora(me: &'static str) -> (String, Arc<Mutex<Vec<(String, String)>>>) {
    let door = TcpListener::bind("127.0.0.1:0").expect("a port");
    let at = door.local_addr().expect("where it is").to_string();
    let came = Arc::new(Mutex::new(Vec::new()));
    let kept = Arc::clone(&came);
    _ = std::thread::Builder::new().spawn(move || {
        for wire in door.incoming().map_while(Result::ok) {
            let mut reader = BufReader::new(wire);
            let (mut first, mut length) = (String::new(), 0usize);
            _ = reader.read_line(&mut first);
            let mut line = String::new();
            while reader.read_line(&mut line).is_ok_and(|read| read > 0) && !line.trim().is_empty() {
                length = line.to_lowercase().strip_prefix("content-length:").and_then(|rest| rest.trim().parse().ok()).unwrap_or(length);
                line.clear();
            }
            let mut body = vec![0; length];
            _ = reader.read_exact(&mut body);
            let mut part = first.split_whitespace();
            let (verb, path) = (part.next().unwrap_or_default().to_string(), part.next().unwrap_or_default().to_string());
            let (status, answer) = match (verb.as_str(), path.as_str()) {
                ("GET", "/me") => ("200 OK", me),
                ("POST", room) if room.starts_with("/room/") => {
                    kept.lock().expect("what came").push((path.clone(), String::from_utf8_lossy(&body).to_string()));
                    ("200 OK", "{}")
                }
                _ => ("404 Not Found", "{}"),
            };
            let answer = format!("HTTP/1.1 {status}\r\nSet-Cookie: phi_sid=test; Path=/\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{answer}", answer.len());
            _ = reader.get_mut().write_all(answer.as_bytes());
        }
    });
    (at, came)
}

/// A window of that size whose person is who that Phiora says, in the lobby.
fn lobby(at: &str, size: PSize) -> (Phiogy, PStage, Rc<PLook>) {
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(None, Some(Phiora::at(at))));
    let mut stage = app.stage();
    stage.lay(size, PMode::of_width(size.width));
    assert!(app.desk().show("lobby"));
    stage.lay(size, PMode::of_width(size.width));
    (app, stage, look)
}

#[test]
fn a_guest_is_asked_to_sign_in_where_the_field_would_be_and_says_likes_and_pins_nothing() {
    // The review of 6 December: a guest typed and sent, it stayed in their own documents, nobody else saw it, and
    // nothing said so. Now a guest Phiora knows by no name has no field, on the desk and in a hand alike.
    let (at, came) = phiora(GUEST);
    for size in [DESK, HAND] {
        let (app, mut stage, look) = lobby(&at, size);
        let desk = app.desk();
        assert!(desk.kept.guest() && !desk.talks());
        let label = desk.plate("lobby").expect("the lobby").label;
        let (ask, write, go) = (desk.text.fill("stream.signin", "room", &label), desk.text.fill("stream.write", "room", &label), desk.text.get("account.signIn").to_string());
        let text = shown(&stage, &look);
        assert!(said(&text, &ask) && text.contains(&go) && !said(&text, &write), "{size:?} {text:?}");
        // Typing and Enter write nothing; nor does the desk take words, a like or a pin from them.
        "Hello".chars().chain([PEvent::ENTER]).for_each(|key| _ = stage.send(&PEvent::KeyDown(key)));
        let before = (desk.said().len(), desk.mark(&one(&app, "d2")), desk.pinned(&one(&app, "d3")));
        assert!(!desk.write("Hello there"));
        desk.give("d2", "heart");
        desk.pin(&one(&app, "d3"));
        assert_eq!((desk.said().len(), desk.mark(&one(&app, "d2")), desk.pinned(&one(&app, "d3"))), before);
        assert_eq!(desk.kept.get("sent"), Value::Null);
        // No message offers a like or a pin to them.
        let (like, pin) = (desk.text.get("room.like").to_string(), desk.text.get("room.pin").to_string());
        let words: Vec<String> = drawn(&stage, &look).into_iter().filter_map(|mark| match mark { PMark::Text { text, .. } => Some(text), _ => None }).collect();
        assert!(!words.contains(&like) && !words.contains(&pin), "{words:?}");
        // Sign in opens the sign-in.
        let press = drawn(&stage, &look).into_iter().rev().find_map(|mark| match mark {
            PMark::Text { at, text, .. } if text == go => Some(at.plus(PPoint::new(2.0, 2.0))),
            _ => None,
        });
        assert!(stage.send(&PEvent::PointerDown(press.expect("Sign in at the stream's foot"))));
        assert_eq!(stage.window.modal(), Some(SIGNIN), "{size:?}");
        desk.kept.settle();
    }
    assert!(came.lock().expect("what came").is_empty(), "a guest asked nothing of a room");
}

#[test]
fn one_signed_in_still_writes_and_the_room_s_people_get_it_through_phiora() {
    let (at, came) = phiora(NOOR);
    let (app, stage, look) = lobby(&at, DESK);
    let desk = app.desk();
    assert!(!desk.kept.guest() && desk.talks());
    let label = desk.plate("lobby").expect("the lobby").label;
    let text = shown(&stage, &look);
    assert!(said(&text, &desk.text.fill("stream.write", "room", &label)) && !said(&text, &desk.text.fill("stream.signin", "room", &label)), "{text:?}");
    assert!(desk.write("Hello there"));
    assert_eq!(desk.said().last().map(|one| one.text.clone()), Some("Hello there".to_string()));
    desk.give("d2", "heart");
    // What they did went to the room on Phiora, where its people read it.
    desk.kept.settle();
    let came = came.lock().expect("what came").clone();
    assert!(came.iter().any(|(path, body)| path == "/room/phiogy/lobby" && body.contains("Hello there")), "{came:?}");
    assert!(came.iter().any(|(path, body)| path.starts_with("/room/phiogy/lobby/") && body.contains("heart")), "{came:?}");
}
