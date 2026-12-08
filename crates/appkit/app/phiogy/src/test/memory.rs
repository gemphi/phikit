//! Memories (Snapchat's Memories): the snaps and files the person saved,
//! as a grid reached from the profile, each cell opening full-screen. The
//! grid is the same list as their files (`kept/mine.rs`), drawn by
//! appkit's one collection renderer; saving a snap goes through the share
//! path (`kept/media.rs`), so what was shared is what the grid holds.
//! Tested at the sheet, against something that answers as Phiora does.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpListener;
use std::rc::Rc;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use appkit::pui::PApp;
use appkit::pui::core::PMode;
use appkit::service::PStore;
use serde_json::json;

use super::{AT, shown, site};
use crate::Phiogy;
use crate::kept::Kept;
use crate::phiora::Phiora;

const ME: &str = r#"{"id":"acct_ana","name":"Ana","handle":"ana","guest":false}"#;
const PNG: &[u8] = b"\x89PNG\r\n\x1a\n picture";

/// Something that answers as Phiora does: the person's saved media, which
/// begins with one picture and grows by one each time a file is sent (so
/// "saving a snap adds it"); the picture read back; a file sent taken,
/// and a message said kept. Where it listens, and how many it now holds.
fn phiora() -> (String, Arc<AtomicUsize>) {
    let door = TcpListener::bind("127.0.0.1:0").expect("a port");
    let at = door.local_addr().expect("where it is").to_string();
    let saved = Arc::new(AtomicUsize::new(1));
    let held = Arc::clone(&saved);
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
            let first = first.trim().to_string();
            let mine = |how: usize| {
                let one = |n: usize| json!({ "id": format!("p{n}.png"), "kind": "picture", "type": "image/png", "name": format!("snap-{n}.png"), "size": 9, "at": 1764000000000u64 - n as u64, "app": "phiogy", "room": "lobby", "where": "Lobby", "open": format!("/room/phiogy/lobby/media/p{n}.png") });
                json!({ "rows": (1..=how).rev().map(one).collect::<Vec<_>>() }).to_string().into_bytes()
            };
            let (status, answer): (&str, Vec<u8>) = match first.split_whitespace().take(2).collect::<Vec<_>>()[..] {
                ["GET", "/me"] => ("200 OK", ME.as_bytes().to_vec()),
                ["GET", "/media/mine"] => ("200 OK", mine(held.load(Ordering::Relaxed))),
                ["POST", path] if path.starts_with("/room/phiogy/lobby/media?name=") => {
                    let n = held.fetch_add(1, Ordering::Relaxed) + 1;
                    ("201 Created", json!({ "media": { "id": format!("p{n}.png"), "kind": "picture", "type": "image/png", "name": format!("snap-{n}.png"), "size": body.len() } }).to_string().into_bytes())
                }
                ["POST", "/room/phiogy/lobby"] => ("201 Created", json!({ "message": {} }).to_string().into_bytes()),
                ["GET", path] if path.starts_with("/room/phiogy/lobby/media/") => ("200 OK", PNG.to_vec()),
                _ => ("404 Not Found", b"{}".to_vec()),
            };
            let head = format!("HTTP/1.1 {status}\r\nSet-Cookie: phi_sid=test; Path=/\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", answer.len());
            _ = reader.get_mut().write_all(head.as_bytes());
            _ = reader.get_mut().write_all(&answer);
        }
    });
    (at, saved)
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
    let at = std::env::temp_dir().join(format!("phiogy-memory-{}-{name}", std::process::id()));
    _ = std::fs::remove_dir_all(&at);
    std::fs::create_dir_all(&at).expect("a folder");
    at
}

/// Phiogy signed in as Ana, answered by the stand-in at `at`, its files
/// kept in `store`.
fn signed(at: &str, store: PStore) -> Phiogy {
    let look = Rc::new(Phiogy::look(""));
    Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(Some(store), Some(Phiora::at(at))))
}

#[test]
fn memories_show_the_person_s_saved_media_as_a_grid_and_a_cell_opens_full_screen() {
    let (at, _) = phiora();
    let look = Rc::new(Phiogy::look(""));
    let app = signed(&at, PStore::at(&folder("grid").to_string_lossy()));
    let desk = app.desk();
    let hand = super::HAND;
    let mut stage = app.stage();
    stage.lay(hand, PMode::of_width(hand.width));
    assert!(stage.deed(&crate::part::Way::step("memories")), "the path shows the memories");
    // The grid comes off the window's thread: the person's own saved
    // snap, under the bar that names the screen. A cell cuts its name to
    // the room it has, so it is looked for as it is drawn (`said`).
    assert!(until(|| {
        stage.tick();
        stage.lay(hand, PMode::of_width(hand.width));
        super::said(&shown(&stage, &look), "snap-1.png")
    }), "{:?}", shown(&stage, &look));
    let text = shown(&stage, &look);
    assert!(text.contains(&"Memories".to_string()) && text.contains(&"PNG".to_string()), "the grid is under its bar, each cell tagged: {text:?}");
    // A press on the cell (its kind tag is inside it) opens it
    // full-screen: Open to read it.
    assert!(super::press(&mut stage, &look, "PNG"), "the cell is pressed");
    assert!(until(|| {
        stage.tick();
        stage.lay(hand, PMode::of_width(hand.width));
        shown(&stage, &look).contains(&"Open".to_string())
    }), "the cell opens full-screen: {:?}", shown(&stage, &look));
    // Open reads the file under the person's session, into their folder.
    assert!(super::press(&mut stage, &look, "Open"));
    assert!(until(|| {
        stage.tick();
        desk.kept.local("phiogy/lobby", "p1.png", "snap-1.png").is_file()
    }), "Open reads the snap to this disk");
}

#[test]
fn saving_a_snap_adds_it_to_memories() {
    let (at, saved) = phiora();
    let look = Rc::new(Phiogy::look(""));
    let shelf = folder("add");
    let app = signed(&at, PStore::at(&shelf.to_string_lossy()));
    let desk = app.desk();
    let hand = super::HAND;
    let mut stage = app.stage();
    stage.lay(hand, PMode::of_width(hand.width));
    assert!(stage.deed(&crate::part::Way::step("memories")), "the path shows the memories");
    // One saved snap to begin with: one picture tile (one `PNG` tag).
    let tiles = |stage: &appkit::pui::window::PStage| shown(stage, &look).iter().filter(|line| *line == "PNG").count();
    assert!(until(|| {
        stage.tick();
        stage.lay(hand, PMode::of_width(hand.width));
        tiles(&stage) == 1
    }), "{:?}", shown(&stage, &look));
    // Save a snap: share a picture of this disk through the share path.
    let snap = shelf.join("new-snap.png");
    std::fs::write(&snap, PNG).expect("a snap on disk");
    desk.kept.share("phiogy/lobby", &snap, "msg-1", "").expect("the snap is shared");
    assert!(until(|| saved.load(Ordering::Relaxed) >= 2), "the snap reached the room");
    // Memories, looked at afresh, now holds it too: two tiles.
    desk.kept.mine_again();
    assert!(until(|| {
        stage.tick();
        stage.lay(hand, PMode::of_width(hand.width));
        tiles(&stage) == 2
    }), "the saved snap is in Memories now: {:?}", shown(&stage, &look));
}

#[test]
fn a_guest_has_no_memories() {
    let (app, mut stage, look) = super::staged(super::HAND);
    assert!(stage.deed(&crate::part::Way::step("memories")), "the path shows the memories");
    for _ in 0..8 {
        stage.tick();
        stage.lay(super::HAND, PMode::of_width(super::HAND.width));
    }
    let text = shown(&stage, &look);
    assert!(text.contains(&"Memories".to_string()), "the screen is still there: {text:?}");
    assert!(!text.iter().any(|line| line.starts_with("snap-")), "a guest has none of the person's snaps: {text:?}");
    drop(app);
}
