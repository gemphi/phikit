//! Sharing pictures, videos and files in a room so its people see them,
//! as the web's room does: a file of this disk sent to the room under the
//! person's session and carried by a message of its own; what the room's
//! people shared read back through Phiora (a poster from the media store
//! through the link Phiora gives) and drawn where it was posted, a video
//! under the play mark, a file as a card with its name and size; and a
//! file kept where the person says. Asked of something that answers as
//! Phiora does (`media.mjs`).

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpListener;
use std::rc::Rc;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode};
use appkit::service::PStore;
use serde_json::{Value, json};

use super::{AT, DESK, drawn, site};
use crate::Phiogy;
use crate::kept::Kept;
use crate::kept::media::Then;
use crate::phiora::Phiora;

const ME: &str = r#"{"id":"acct_ana","name":"Ana","handle":"ana","guest":false}"#;
const PNG: &[u8] = b"\x89PNG\r\n\x1a\n picture";
const JPG: &[u8] = b"\xff\xd8\xff poster";
const PDF: &[u8] = b"%PDF-1.4 the plan";

/// What was asked: its first line, its type, and its body.
type Asked = (String, String, Vec<u8>);

/// Something that answers as Phiora does for one room: a file sent to it
/// taken, a message said in it kept, the room read with a message that
/// carries a picture, a video with its poster and a file, and each of
/// those read (the poster through a link to the media store). Where it
/// listens, and everything it was asked.
fn phiora() -> (String, Arc<Mutex<Vec<Asked>>>) {
    let door = TcpListener::bind("127.0.0.1:0").expect("a port");
    let at = door.local_addr().expect("where it is").to_string();
    let (heard, told, here) = (Arc::new(Mutex::new(Vec::new())), Arc::new(Mutex::new(Vec::<Asked>::new())), at.clone());
    let kept = Arc::clone(&heard);
    _ = std::thread::Builder::new().spawn(move || {
        for wire in door.incoming().map_while(Result::ok) {
            let mut reader = BufReader::new(wire);
            let (mut first, mut length, mut kind) = (String::new(), 0usize, String::new());
            _ = reader.read_line(&mut first);
            let mut line = String::new();
            while reader.read_line(&mut line).is_ok_and(|read| read > 0) && !line.trim().is_empty() {
                let low = line.to_lowercase();
                length = low.strip_prefix("content-length:").and_then(|rest| rest.trim().parse().ok()).unwrap_or(length);
                kind = low.strip_prefix("content-type:").map(|rest| rest.trim().to_string()).unwrap_or(kind);
                line.clear();
            }
            let mut body = vec![0; length];
            _ = reader.read_exact(&mut body);
            let first = first.trim().to_string();
            kept.lock().expect("what was asked").push((first.clone(), kind, body.clone()));
            let room = json!({
                "key": "phiogy/lobby", "kind": "host", "can": ["see", "write"], "stamp": "1",
                "message": [{ "id": "m100", "by": "acct_ben", "at": 1764000000000u64, "media": [
                    { "id": "p1.png", "kind": "picture", "type": "image/png", "name": "shot.png", "size": 9 },
                    { "id": "v1.mp4", "kind": "video", "type": "video/mp4", "name": "trip.mp4", "size": 9000, "poster": "p2.jpg" },
                    { "id": "f1.pdf", "kind": "file", "type": "application/pdf", "name": "plan v2.pdf", "size": 2_516_582 }
                ] }],
                "mark": {}, "people": [{ "id": "acct_ben", "name": "Ben" }]
            });
            let (status, more, answer): (&str, String, Vec<u8>) = match first.split_whitespace().take(2).collect::<Vec<_>>()[..] {
                ["GET", "/me"] => ("200 OK", String::new(), ME.as_bytes().to_vec()),
                // The person's own files across their rooms, newest first.
                ["GET", "/media/mine"] => {
                    let rows = json!({ "rows": [
                        { "id": "p1.png", "kind": "picture", "type": "image/png", "name": "shot.png", "size": 9, "at": 1764000000000u64, "app": "phiogy", "room": "lobby", "where": "lobby", "open": "/room/phiogy/lobby/media/p1.png" },
                        { "id": "f1.pdf", "kind": "file", "type": "application/pdf", "name": "plan v2.pdf", "size": 2_516_582, "at": 1763000000000u64, "app": "phiogy", "room": "lobby", "where": "lobby", "open": "/room/phiogy/lobby/media/f1.pdf" }
                    ] });
                    ("200 OK", String::new(), rows.to_string().into_bytes())
                }
                ["POST", path] if path.starts_with("/room/phiogy/lobby/media?name=") => {
                    let media = json!({ "media": { "id": "f9.pdf", "kind": "file", "type": "application/pdf", "name": "plan v2.pdf", "size": body.len() } });
                    ("201 Created", String::new(), media.to_string().into_bytes())
                }
                ["POST", "/room/phiogy/lobby"] => {
                    told.lock().expect("what was said").push((first.clone(), String::new(), body.clone()));
                    ("201 Created", String::new(), json!({ "message": serde_json::from_slice::<Value>(&body).unwrap_or_default() }).to_string().into_bytes())
                }
                ["GET", path] if path.starts_with("/room/phiogy/lobby?") || path == "/room/phiogy/lobby" => ("200 OK", String::new(), room.to_string().into_bytes()),
                ["GET", "/room/phiogy/lobby/media/p1.png"] => ("200 OK", String::new(), PNG.to_vec()),
                ["GET", "/room/phiogy/lobby/media/p2.jpg"] => ("302 Found", format!("Location: http://{here}/store/p2?signed=1\r\n"), Vec::new()),
                ["GET", "/store/p2?signed=1"] => ("200 OK", String::new(), JPG.to_vec()),
                ["GET", "/room/phiogy/lobby/media/f1.pdf?download"] | ["GET", "/room/phiogy/lobby/media/f1.pdf"] => ("200 OK", String::new(), PDF.to_vec()),
                _ => ("404 Not Found", String::new(), b"{}".to_vec()),
            };
            let head = format!("HTTP/1.1 {status}\r\nSet-Cookie: phi_sid=test; Path=/\r\n{more}Content-Length: {}\r\nConnection: close\r\n\r\n", answer.len());
            _ = reader.get_mut().write_all(head.as_bytes());
            _ = reader.get_mut().write_all(&answer);
        }
    });
    (at, heard)
}

/// Wait until `done` says so, or a while passed.
fn until(mut done: impl FnMut() -> bool) -> bool {
    let began = Instant::now();
    while !done() && began.elapsed() < Duration::from_secs(15) {
        std::thread::sleep(Duration::from_millis(50));
    }
    done()
}

/// A folder of the system's own for this test alone.
fn folder(name: &str) -> std::path::PathBuf {
    let at = std::env::temp_dir().join(format!("phiogy-share-{}-{name}", std::process::id()));
    _ = std::fs::remove_dir_all(&at);
    std::fs::create_dir_all(&at).expect("a folder");
    at
}

#[test]
fn a_file_of_this_disk_is_sent_to_the_room_and_carried_by_a_message_of_its_own() {
    let (at, heard) = phiora();
    let look = Rc::new(Phiogy::look(""));
    let store = PStore::at(&folder("sent").to_string_lossy());
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(Some(store), Some(Phiora::at(&at))));
    let desk = app.desk();
    assert!(desk.show("lobby"));
    let file = folder("disk").join("plan v2.pdf");
    std::fs::write(&file, PDF).expect("a file");
    assert!(desk.post(&file.to_string_lossy()));
    // The file goes to the room first, as it is, under its name and its type.
    let asked = |path: &str| heard.lock().expect("what was asked").iter().find(|(first, ..)| first.starts_with(path)).cloned();
    assert!(until(|| asked("POST /room/phiogy/lobby ").is_some()), "{:?}", heard.lock().map(|all| all.iter().map(|one| one.0.clone()).collect::<Vec<_>>()));
    let (first, kind, body) = asked("POST /room/phiogy/lobby/media").expect("the file was sent");
    assert_eq!((first.split_whitespace().nth(1), kind.as_str(), body.as_slice()), (Some("/room/phiogy/lobby/media?name=plan%20v2.pdf"), "application/pdf", PDF));
    // Then a message of its own carries it by the id the room gave it.
    let (.., said) = asked("POST /room/phiogy/lobby ").expect("the message was said");
    let said: Value = serde_json::from_slice(&said).expect("JSON");
    assert_eq!(said["media"], json!(["f9.pdf"]));
    assert!(said["ref"].as_str().is_some_and(|id| id.starts_with('m')), "{said}");
    // Nothing is on its way any more, and nothing was refused.
    assert!(until(|| desk.kept.going().is_empty()) && desk.kept.refused().is_empty());
}

#[test]
fn files_chosen_together_each_go_to_the_room_in_a_message_of_their_own() {
    let (at, heard) = phiora();
    let look = Rc::new(Phiogy::look(""));
    let store = PStore::at(&folder("many").to_string_lossy());
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(Some(store), Some(Phiora::at(&at))));
    let desk = app.desk();
    assert!(desk.show("lobby"));
    // Three files, as the system's dialog gives them when three are picked:
    // the kit tells the app of each (`errand::chosen`), in the order given.
    let disk = folder("three");
    let file: Vec<std::path::PathBuf> = ["one.pdf", "two.pdf", "three.pdf"].iter().map(|name| disk.join(name)).collect();
    file.iter().for_each(|file| std::fs::write(file, PDF).expect("a file"));
    let told = appkit::screen::errand::chosen("post", &file);
    assert_eq!(told.len(), 3);
    let mut stage = app.stage();
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(told.iter().all(|word| stage.tell(word)), "each is picked");
    // Picked, they show over the field and go only with Send.
    assert!(!heard.lock().expect("what was asked").iter().any(|(first, ..)| first.contains("/media")), "nothing went before Send");
    assert!(stage.tell("send"), "Send sends what was picked");
    // Each goes to the room, and each is carried by a message of its own.
    let count = |path: &str| heard.lock().expect("what was asked").iter().filter(|(first, ..)| first.starts_with(path)).count();
    assert!(until(|| count("POST /room/phiogy/lobby ") == 3), "{:?}", heard.lock().map(|all| all.iter().map(|one| one.0.clone()).collect::<Vec<_>>()));
    assert_eq!(count("POST /room/phiogy/lobby/media"), 3);
    let said: Vec<Value> = heard.lock().expect("what was asked").iter().filter(|(first, ..)| first.starts_with("POST /room/phiogy/lobby ")).map(|(.., body)| serde_json::from_slice(body).expect("JSON")).collect();
    let mut id: Vec<&str> = said.iter().filter_map(|said| said["ref"].as_str()).collect();
    id.sort_unstable();
    id.dedup();
    assert_eq!(id.len(), 3, "no two messages share an id, though said in the same moment: {said:?}");
    assert!(until(|| desk.kept.going().is_empty()) && desk.kept.refused().is_empty());
}

#[test]
fn the_person_s_own_files_are_listed_as_phiora_has_them_and_one_is_opened() {
    let (at, _) = phiora();
    let store = PStore::at(&folder("mine").to_string_lossy());
    let kept = Kept::open(Some(store), Some(Phiora::at(&at)));
    // Asked for off the window's thread: none yet, then the two, newest first.
    assert!(until(|| kept.mine().len() == 2), "{:?}", kept.mine());
    let mine = kept.mine();
    assert_eq!((mine[0].name.as_str(), mine[0].room.as_str(), mine[0].kind.as_str(), mine[0].place.as_str()), ("shot.png", "phiogy/lobby", "picture", "lobby"));
    assert_eq!((mine[1].name.as_str(), mine[1].size), ("plan v2.pdf", 2_516_582));
    // A size is said in words, in the largest unit it fills.
    let unit = "B KB MB GB";
    assert_eq!([9, 2048, 2_516_582].map(|size| crate::kept::mine::large(size, unit)), ["9 B", "2.0 KB", "2.4 MB"]);
    // One of them is opened by what Phiora opens it by: read, then handed
    // to the system's own program.
    assert!(kept.open_mine("/room/phiogy/lobby/media/p1.png") && !kept.open_mine("/room/phiogy/lobby/media/none"));
    let mut read = Vec::new();
    assert!(until(|| {
        read.extend(kept.ready());
        !read.is_empty()
    }));
    assert_eq!(read[0].1, Then::Open);
    assert_eq!(std::fs::read(&read[0].0).expect("the file read"), PNG);
}

#[test]
fn your_files_shows_what_the_person_shared_and_open_reads_one() {
    let (at, _) = phiora();
    let look = Rc::new(Phiogy::look(""));
    let store = PStore::at(&folder("files").to_string_lossy());
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(Some(store), Some(Phiora::at(&at))));
    let desk = app.desk();
    let hand = super::HAND;
    let mut stage = app.stage();
    stage.lay(hand, PMode::of_width(hand.width));
    assert!(stage.deed(&crate::part::Way::step("files")), "the path shows the files");
    // The list comes off the window's thread: the person's own two, each
    // with how large it is and where it was shared, and no stand-in.
    assert!(until(|| {
        stage.tick();
        stage.lay(hand, PMode::of_width(hand.width));
        super::shown(&stage, &look).contains(&"shot.png".to_string())
    }));
    let text = super::shown(&stage, &look);
    assert!(text.contains(&"Your files".to_string()) && text.contains(&"plan v2.pdf".to_string()) && text.contains(&"2.4 MB - lobby".to_string()), "{text:?}");
    assert!(!text.contains(&"stage-plan.pdf".to_string()), "none of the table's stand-ins: {text:?}");
    // Open reads the file under the person's session, into their folder.
    assert!(super::press(&mut stage, &look, "Open"));
    let read = || [("p1.png", "shot.png"), ("f1.pdf", "plan v2.pdf")].iter().any(|(id, name)| desk.kept.local("phiogy/lobby", id, name).is_file());
    assert!(until(|| {
        stage.tick();
        read()
    }));
}

#[test]
fn what_is_not_taken_is_said_and_not_sent() {
    let (at, heard) = phiora();
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(None, Some(Phiora::at(&at))));
    let desk = app.desk();
    assert!(desk.show("lobby"));
    assert!(!desk.post(concat!(env!("CARGO_MANIFEST_DIR"), "/Cargo.toml")));
    assert_eq!(desk.kept.refused(), ["Cargo.toml is no picture, video or file the room takes."]);
    assert!(!heard.lock().expect("what was asked").iter().any(|(first, ..)| first.contains("/media")));
}

#[test]
fn what_the_room_s_people_shared_is_read_through_phiora_and_drawn_where_it_was_posted() {
    let (at, _) = phiora();
    let look = Rc::new(Phiogy::look(""));
    let store = PStore::at(&folder("read").to_string_lossy());
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(Some(store), Some(Phiora::at(&at))));
    let mut stage = app.stage();
    stage.lay(DESK, PMode::of_width(DESK.width));
    let desk = app.desk();
    assert!(desk.show("lobby"));
    stage.send(&PEvent::KeyUp(' '));
    // Ben's message carries a picture, a video and a file; the picture and the video's poster are read once
    // (the poster from the store, through the link Phiora gave) and drawn from this disk.
    let carried = || desk.said().into_iter().find(|one| one.id == "m100").map(|one| (one.image.clone(), one.media.clone()));
    assert!(until(|| carried().is_some_and(|(image, media)| image.len() == 1 && media.len() == 3 && !media[1].shown.is_empty())), "{:?}", carried());
    let (image, media) = carried().expect("Ben's message");
    let picture = image[0].strip_prefix("file:///").expect("a picture of this disk");
    assert_eq!(std::fs::read(picture).ok().as_deref(), Some(PNG));
    let poster = media[1].shown.strip_prefix("file:///").expect("the poster on this disk");
    assert_eq!(std::fs::read(poster).ok().as_deref(), Some(JPG));
    assert_eq!(media.iter().map(|one| (one.kind.as_str(), one.name.as_str())).collect::<Vec<_>>(), [("picture", "shot.png"), ("video", "trip.mp4"), ("file", "plan v2.pdf")]);
    // Drawn: the picture and the poster, the play mark over the video, the file as a card with its size.
    stage.lay(DESK, PMode::of_width(DESK.width));
    let marks = drawn(&stage, &look);
    let pictured = |key: &str| marks.iter().any(|mark| matches!(mark, PMark::Picture { name, .. } if name == key));
    assert!(pictured(&image[0]) && pictured(&media[1].shown));
    let icon = |wanted: &str| marks.iter().any(|mark| matches!(mark, PMark::Icon { name, .. } if name == wanted));
    assert!(icon("play") && icon("file") && icon("download"));
    let text = |wanted: &str| marks.iter().any(|mark| matches!(mark, PMark::Text { text, .. } if text == wanted));
    assert!(text("plan v2.pdf") && text("2.4 MB"));
    // The file is read when the person asks to keep it, and handed over to be kept where they say, by its own name.
    desk.kept.take("phiogy/lobby", "f1.pdf", "plan v2.pdf", Then::Keep);
    let mut ready = Vec::new();
    assert!(until(|| {
        ready.extend(desk.kept.ready());
        !ready.is_empty()
    }));
    let (path, then) = ready[0].clone();
    assert_eq!((path.file_name().map(|name| name.to_string_lossy().to_string()).as_deref(), then), (Some("plan v2.pdf"), Then::Keep));
    assert_eq!(std::fs::read(&path).ok().as_deref(), Some(PDF));
}
