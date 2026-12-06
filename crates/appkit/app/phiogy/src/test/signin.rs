//! The account drawer: a guest is led to the sign-in page (no password
//! is asked anywhere), and, signed in, sees the sessions, signs the
//! others out and takes their data out. Asked of something that answers
//! as Phiora does, which lets anyone be its one member to try things.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpListener;
use std::rc::Rc;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode, PPoint};
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::PLook;

use super::{AT, DESK, drawn, shown, site};
use crate::Phiogy;
use crate::kept::Kept;
use crate::phiora::Phiora;

const GUEST: &str = r#"{"id":"guest_1","name":"Guest","handle":null,"guest":true,"canDemo":true}"#;
const NOOR: &str = r#"{"id":"u_noor","name":"Noor Hale","handle":"noor.hale","guest":false,"canDemo":true}"#;
const SESSION: &str = r#"[{"id":"a","current":true,"browser":"Phiogy on Windows"},{"id":"b","current":false,"browser":"Chrome on Windows"}]"#;

/// Something that answers as Phiora does: who is asking, its one member
/// to try things, the sessions, and an export. Where it listens.
fn phiora() -> String {
    let door = TcpListener::bind("127.0.0.1:0").expect("a port");
    let at = door.local_addr().expect("where it is").to_string();
    let signed = Arc::new(AtomicBool::new(false));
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
            _ = reader.read_exact(&mut vec![0; length]);
            let path = first.split_whitespace().nth(1).unwrap_or_default();
            let me = match signed.load(Ordering::SeqCst) {
                true => NOOR,
                false => GUEST,
            };
            let (status, body) = match path {
                "/me" => ("200 OK", me),
                "/auth/demo-user" => ("200 OK", r#"[{"id":"u_noor","name":"Noor Hale","handle":"noor.hale"}]"#),
                "/auth/demo" => {
                    signed.store(true, Ordering::SeqCst);
                    ("200 OK", NOOR)
                }
                "/auth/session" => ("200 OK", SESSION),
                "/auth/session/revoke" => ("200 OK", r#"{"ok":true,"revoked":1}"#),
                "/me/export" => ("200 OK", NOOR),
                _ => ("404 Not Found", "{}"),
            };
            let answer = format!("HTTP/1.1 {status}\r\nSet-Cookie: phi_sid=test; Path=/\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}", body.len());
            _ = reader.get_mut().write_all(answer.as_bytes());
        }
    });
    at
}

/// The account open in a window whose documents are that Phiora's.
fn account(at: &str) -> (Phiogy, PStage, Rc<PLook>) {
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(None, Some(Phiora::at(at))));
    let mut stage = app.stage();
    stage.lay(DESK, PMode::of_width(DESK.width));
    assert!(stage.window.apply(&PDeed::Open("account".to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    foot(&mut stage, &look);
    (app, stage, look)
}

/// Turn the wheel until the account's foot is in sight: being
/// somebody is the last thing in it.
fn foot(stage: &mut PStage, look: &PLook) {
    let body = stage.panel().expect("the account is open").body;
    _ = shown(stage, look);
    stage.send(&PEvent::Scroll(body.center(), PPoint::new(0.0, -4000.0)));
}

/// A press on the last line of words that reads so.
fn press(stage: &mut PStage, look: &PLook, wanted: &str) -> bool {
    let at = drawn(stage, look).iter().rev().find_map(|mark| match mark {
        PMark::Text { at, text, .. } if text == wanted => Some(at.plus(PPoint::new(2.0, 2.0))),
        _ => None,
    });
    stage.send(&PEvent::PointerDown(at.unwrap_or_else(|| panic!("{wanted} in the account"))))
}

#[test]
fn step_36_a_guest_is_led_to_the_sign_in_and_no_password_is_asked() {
    let (app, mut stage, look) = account(&phiora());
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    let text = shown(&stage, &look);
    assert!(super::said(&text, &word("account.join")) && !text.iter().any(|line| line.to_lowercase().contains("password")), "{text:?}");
    // Sign in puts the drawer away and opens the sign-in page.
    let signin = word("account.signIn");
    let at = drawn(&stage, &look).iter().find_map(|mark| match mark {
        PMark::Text { at, text, .. } if *text == signin => Some(at.plus(PPoint::new(2.0, 2.0))),
        _ => None,
    });
    assert!(stage.send(&PEvent::PointerDown(at.expect("Sign in in the account"))));
    assert_eq!(stage.window.modal(), Some(crate::part::signin::SIGNIN));
}

#[test]
fn step_37_signed_in_i_see_my_sessions_sign_the_others_out_and_take_my_data_out() {
    let (app, mut stage, look) = account(&phiora());
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    // The one member to try things, asked for on a thread of its own: being them signs in.
    super::ticked(&mut stage, |stage| shown(stage, &look).contains(&"@noor.hale".to_string()));
    foot(&mut stage, &look);
    assert!(press(&mut stage, &look, &word("account.signIn")));
    super::ticked(&mut stage, |_| !desk.kept.guest());
    assert!(!desk.kept.guest());
    // The sessions are asked for off the window's thread: here they are waited for.
    _ = desk.kept.session();
    desk.kept.arrive();
    foot(&mut stage, &look);
    let text = shown(&stage, &look);
    let wanted = ["Noor Hale".to_string(), "@noor.hale".to_string(), word("account.signOut"), word("account.session"), "Phiogy on Windows".to_string(), word("account.this"), "Chrome on Windows".to_string(), word("account.other"), word("account.alone"), word("account.data")];
    assert!(wanted.iter().all(|line| super::said(&text, line)) && !text.iter().any(|line| line.to_lowercase().contains("password")), "{text:?}");
    assert!(press(&mut stage, &look, &word("account.alone")));
    // Everything Phiora keeps about me is written to a file, and the
    // system is asked where a copy is to be kept.
    assert!(press(&mut stage, &look, &word("account.export")));
    // Phiora writes it on a thread of its own: the ask of the system comes with a later frame.
    let mut asked = Vec::new();
    for _ in 0..300 {
        stage.tick();
        asked.extend(stage.errand());
        if !asked.is_empty() {
            break;
        }
        std::thread::sleep(std::time::Duration::from_millis(10));
    }
    let [PDeed::Save(file)] = asked.as_slice() else { panic!("{asked:?}") };
    assert!(std::fs::read_to_string(file).is_ok_and(|all| all.contains("noor.hale")), "{file}");
}
