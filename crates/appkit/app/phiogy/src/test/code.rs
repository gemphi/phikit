//! Signing in by a code mailed, on the sign-in page: the email first, a
//! code asked for, the code typed, and the person signed in, the first
//! time as a new account. Asked of something that answers as Phiora does
//! with Phione beside it on this machine, which hands the code back.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpListener;
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode, PPoint, PSheet};
use appkit::theme::PTheme;
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::PLook;

use super::tools::typed;
use super::{AT, DESK, drawn, shown, site, ticked};
use crate::Phiogy;
use crate::kept::Kept;
use crate::part::signin::SIGNIN;
use crate::phiora::Phiora;

const GUEST: &str = r#"{"id":"guest_1","name":"Guest","handle":null,"guest":true,"canDemo":false}"#;
const NEW: &str = r#"{"id":"guest_1","name":"noor","handle":"noor","guest":false,"canDemo":false,"new":true}"#;
const WRONG: &str = r#"{"error":"code","message":"That code is wrong or has run out."}"#;

/// Something that answers as Phiora does with Phione beside it: a code
/// asked for (handed back where `show`), and taken when it is `482913`.
/// Where it listens, and every body it was sent.
fn phiora(show: bool) -> (String, Arc<Mutex<Vec<String>>>) {
    let door = TcpListener::bind("127.0.0.1:0").expect("a port");
    let at = door.local_addr().expect("where it is").to_string();
    let (signed, heard) = (Arc::new(AtomicBool::new(false)), Arc::new(Mutex::new(Vec::new())));
    let told = Arc::clone(&heard);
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
            let body = String::from_utf8_lossy(&body).to_string();
            told.lock().expect("the bodies").push(body.clone());
            let path = first.split_whitespace().nth(1).unwrap_or_default();
            // A far server takes a while to mail a code: an address that says `slow` is answered late.
            if path == "/auth/code" && body.contains("slow") {
                std::thread::sleep(std::time::Duration::from_millis(1500));
            }
            let (status, said) = match path {
                "/me" if signed.load(Ordering::SeqCst) => ("200 OK", NEW.to_string()),
                "/me" => ("200 OK", GUEST.to_string()),
                "/auth/code" if show => ("200 OK", r#"{"ok":true,"wait":45,"life":600,"devCode":"482913"}"#.to_string()),
                "/auth/code" => ("200 OK", r#"{"ok":true,"wait":45,"life":600}"#.to_string()),
                "/auth/code/take" if body.contains("482913") => {
                    signed.store(true, Ordering::SeqCst);
                    ("200 OK", NEW.to_string())
                }
                "/auth/code/take" => ("400 Bad Request", WRONG.to_string()),
                _ => ("404 Not Found", "{}".to_string()),
            };
            let answer = format!("HTTP/1.1 {status}\r\nSet-Cookie: phi_sid=test; Path=/\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{said}", said.len());
            _ = reader.get_mut().write_all(answer.as_bytes());
        }
    });
    (at, heard)
}

/// The sign-in open in a window whose documents are that Phiora's.
fn gate(at: &str) -> (Phiogy, PStage, Rc<PLook>) {
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(None, Some(Phiora::at(at))));
    let mut stage = app.stage();
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(stage.window.apply(&PDeed::Open(SIGNIN.to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    (app, stage, look)
}

/// The page asks for a code on a thread of its own: it is ticked until the code's answer is shown (or a while passed).
fn answer_of(stage: &mut PStage, look: &PLook, said: &str) -> String {
    ticked(stage, |stage| shown(stage, look).join(" ").contains(said));
    shown(stage, look).join(" ")
}

/// A press on the first line of words that reads so.
fn press(stage: &mut PStage, look: &PLook, wanted: &str) -> bool {
    let at = drawn(stage, look).iter().find_map(|mark| match mark {
        PMark::Text { at, text, .. } if text == wanted => Some(at.plus(PPoint::new(2.0, 2.0))),
        _ => None,
    });
    stage.send(&PEvent::PointerDown(at.unwrap_or_else(|| panic!("{wanted} on the sign-in"))))
}

#[test]
fn an_email_and_the_code_mailed_sign_me_in_and_the_first_time_make_my_account() {
    let (at, heard) = phiora(true);
    let (app, mut stage, look) = gate(&at);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    // The email is typed first: the field that has the keys as the page opens.
    typed(&mut stage, "noor@example.com");
    assert!(press(&mut stage, &look, &word("signin.send")));
    let text = answer_of(&mut stage, &look, &desk.text.fill("signin.sent", "to", "noor@example.com"));
    assert!(text.contains(&desk.text.fill("signin.sent", "to", "noor@example.com")), "{text:?}");
    // The code, handed back on this machine, is in its field, which has the keys: Enter signs in.
    assert!(text.contains("482913"), "{text:?}");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    ticked(&mut stage, |_| !desk.kept.guest());
    assert!(!desk.kept.guest(), "signed in as the account the code made");
    let heard = heard.lock().expect("the bodies").join("\n");
    assert!(heard.contains(r#""login":"noor@example.com""#) && heard.contains(r#""code":"482913""#), "{heard}");
}

#[test]
fn a_wrong_code_is_said_in_phioras_words_and_nobody_is_signed_in() {
    let (at, _) = phiora(false);
    let (app, mut stage, look) = gate(&at);
    let desk = app.desk();
    typed(&mut stage, "noor.hale");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)), "Enter in the email field asks for a code");
    let text = answer_of(&mut stage, &look, desk.text.get("signin.sent.handle"));
    assert!(text.contains(&desk.text.get("signin.sent.handle").to_string()), "a handle's address is never said: {text:?}");
    typed(&mut stage, "111111");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    let text = answer_of(&mut stage, &look, "That code is wrong or has run out.");
    assert!(text.contains("That code is wrong or has run out.") && desk.kept.guest(), "{text:?}");
}

#[test]
fn paste_on_the_sign_in_asks_the_screen_to_type_what_was_copied_into_that_field() {
    let (at, _) = phiora(false);
    let (app, mut stage, look) = gate(&at);
    let paste = app.desk().text.get("signin.paste").to_string();
    // Pasting is the screen's errand, as copying is: the page only asks for it.
    assert!(press(&mut stage, &look, &paste));
    assert_eq!(stage.errand(), [PDeed::Paste]);
    // What the screen types then goes to the email field, which has the keys.
    typed(&mut stage, "noor@example.com");
    assert!(shown(&stage, &look).join(" ").contains("noor@example.com"));
}

#[test]
fn while_a_code_is_on_its_way_the_field_lets_go_and_the_spinner_turns() {
    let (at, _) = phiora(false);
    let (app, mut stage, look) = gate(&at);
    let desk = app.desk();
    typed(&mut stage, "slow@example.com");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    stage.tick();
    stage.lay(DESK, PMode::of_width(DESK.width));
    let mut sheet = PSheet::new(look.as_ref());
    stage.draw(&mut sheet);
    // No caret: no field has the keys, so a phone's keyboard goes away.
    assert!(sheet.caret.is_none(), "the field let go of the keys");
    // The spinner's dots: round, no wider than its largest.
    let (dot, count) = (look.size("spin.dot").unwrap_or_default(), look.size("spin.count").unwrap_or_default() as usize);
    let dots = sheet.mark.iter().filter(|mark| matches!(mark, PMark::Fill { rect, radius, .. } if rect.size.width <= dot && *radius * 2.0 == rect.size.width)).count();
    assert!(dots >= count, "{dots} dots of {count}");
    // The answer came: the spinner is gone and the code field has the keys.
    let text = answer_of(&mut stage, &look, &desk.text.fill("signin.sent", "to", "slow@example.com"));
    assert!(text.contains(&desk.text.fill("signin.sent", "to", "slow@example.com")), "{text:?}");
}
