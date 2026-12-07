//! Signing in with a handle and a password, the sessions, and taking
//! one's data out: asked of something that answers as Phiora does,
//! and either takes the sign-in or refuses it. No account is made and
//! no password of anybody's is used: what is typed here is nonsense.
//! And the way in by a code: the step kept to come back to, and the
//! username step (`part/way/join.rs`).

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpListener;
use std::rc::Rc;
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode, PPoint};
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::{PLook, PTheme};

use super::tools::typed;
use super::{AT, DESK, HAND, drawn, shown, site};
use crate::Phiogy;
use crate::kept::Kept;
use crate::part::Way;
use crate::phiora::Phiora;

const GUEST: &str = r#"{"id":"guest_1","name":"Guest","handle":null,"guest":true,"canDemo":false}"#;
const NOOR: &str = r#"{"id":"u_noor","name":"Noor Hale","handle":"noor.hale","guest":false,"canDemo":false}"#;
const NOOR2: &str = r#"{"id":"u_noor","name":"Noor Hale","handle":"noor2","guest":false,"canDemo":false}"#;
const TAKEN: &str = r#"{"error":"handle_taken","message":"That handle is taken."}"#;
const WRONG: &str = r#"{"error":"bad_credentials","message":"Handle or password is wrong."}"#;
const SESSION: &str = r#"[{"id":"a","current":true,"browser":"Phiogy on Windows"},{"id":"b","current":false,"browser":"Chrome on Windows"}]"#;

/// Something that answers as Phiora does: who is asking, a sign-in it
/// takes or refuses, the sessions, and an export. Where it listens.
fn phiora(grant: bool) -> String {
    let door = TcpListener::bind("127.0.0.1:0").expect("a port");
    let at = door.local_addr().expect("where it is").to_string();
    let signed = Arc::new(AtomicBool::new(false));
    let renamed = Arc::new(AtomicBool::new(false));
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
            let mut sent = vec![0; length];
            _ = reader.read_exact(&mut sent);
            let sent = String::from_utf8_lossy(&sent).to_string();
            let (method, path) = (first.split_whitespace().next().unwrap_or_default(), first.split_whitespace().nth(1).unwrap_or_default());
            let me = match (signed.load(Ordering::SeqCst), renamed.load(Ordering::SeqCst)) {
                (true, true) => NOOR2,
                (true, false) => NOOR,
                (false, _) => GUEST,
            };
            let (status, body) = match (path, grant) {
                ("/me", _) if method == "PATCH" && sent.contains("taken") => ("409 Conflict", TAKEN),
                ("/me", _) if method == "PATCH" => {
                    renamed.store(true, Ordering::SeqCst);
                    ("200 OK", NOOR2)
                }
                ("/me", _) => ("200 OK", me),
                ("/auth/signin", true) | ("/auth/code/take", true) => {
                    signed.store(true, Ordering::SeqCst);
                    ("200 OK", NOOR)
                }
                ("/auth/code", _) => ("200 OK", r#"{"devCode":"123456"}"#),
                ("/access", _) => ("200 OK", r#"{"state":"asked"}"#),
                ("/auth/signin", false) => ("401 Unauthorized", WRONG),
                ("/auth/session", _) => ("200 OK", SESSION),
                ("/auth/session/revoke", _) => ("200 OK", r#"{"ok":true,"revoked":1}"#),
                ("/me/export", _) => ("200 OK", NOOR),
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
fn step_36_a_password_is_never_drawn_and_what_phiora_refuses_is_said_in_its_words() {
    let (app, mut stage, look) = account(&phiora(false));
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    let text = shown(&stage, &look);
    assert!(text.contains(&word("account.handle")) && text.contains(&word("account.secret")), "{text:?}");
    // The handle is typed first; a press on the other field gives it
    // the keys.
    typed(&mut stage, "noor.hale");
    assert!(press(&mut stage, &look, &word("account.secret")));
    typed(&mut stage, "not-it");
    let text = shown(&stage, &look);
    let mark = look.word("control.mask").unwrap_or_default().repeat(6);
    assert!(text.contains(&"noor.hale".to_string()) && text.contains(&mark) && !text.iter().any(|line| line.contains("not-it")), "{text:?}");
    // Refused: Phiora's own words, once its answer came; the password is gone from the
    // field, and the person is who they were.
    assert!(press(&mut stage, &look, &word("account.signIn")));
    super::ticked(&mut stage, |stage| shown(stage, &look).contains(&"Handle or password is wrong.".to_string()));
    let text = shown(&stage, &look);
    assert!(text.contains(&"Handle or password is wrong.".to_string()) && !text.contains(&mark) && desk.kept.guest(), "{text:?}");
}

#[test]
fn step_37_signed_in_i_see_my_sessions_sign_the_others_out_and_take_my_data_out() {
    let (app, mut stage, look) = account(&phiora(true));
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    typed(&mut stage, "noor.hale");
    assert!(press(&mut stage, &look, &word("account.secret")));
    typed(&mut stage, "not-it");
    // Enter signs in, as the control does; the answer comes while the drawer goes on.
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    super::ticked(&mut stage, |_| !desk.kept.guest());
    assert!(!desk.kept.guest());
    // The sessions are asked for off the window's thread: here they are waited for.
    _ = desk.kept.session();
    desk.kept.arrive();
    foot(&mut stage, &look);
    let text = shown(&stage, &look);
    let wanted = ["Noor Hale".to_string(), "@noor.hale".to_string(), word("account.signOut"), word("account.session"), "Phiogy on Windows".to_string(), word("account.this"), "Chrome on Windows".to_string(), word("account.other"), word("account.alone"), word("account.data")];
    assert!(wanted.iter().all(|line| super::said(&text, line)) && !text.contains(&word("account.handle")), "{text:?}");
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

#[test]
fn step_82_i_come_back_where_i_left_off_on_the_way_in_and_choose_my_username() {
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(None, Some(Phiora::at(&phiora(true)))));
    let mut stage = app.stage();
    let desk = app.desk();
    let lay = |stage: &mut PStage| stage.lay(HAND, PMode::of_width(HAND.width));
    let go = |stage: &mut PStage, screen: &str| {
        assert!(stage.deed(&PDeed::Jump(0)) | stage.deed(&Way::step(screen)));
        lay(stage);
        stage.tick();
        lay(stage);
    };
    // Phiora answers on a thread of its own: the window is ticked until the screen came.
    let until = |stage: &mut PStage, wanted: &str| {
        for _ in 0..300 {
            stage.tick();
            lay(stage);
            if shown(stage, &look).contains(&wanted.to_string()) {
                return true;
            }
            std::thread::sleep(std::time::Duration::from_millis(10));
        }
        false
    };
    let step = || (desk.choice.get("way/step"), desk.choice.get("way/login"));
    // A code asked for: the login is kept, and the code's screen is the
    // step; closed here, the next window says Welcome back.
    go(&mut stage, "signin");
    assert!(press(&mut stage, &look, "Your username"));
    typed(&mut stage, "noor.hale");
    assert!(press(&mut stage, &look, "Send me a code") && until(&mut stage, "Access Code"));
    assert_eq!(step(), ("code".to_string(), "noor.hale".to_string()));
    assert_eq!(Way::first_of(desk, false), "resume");
    // The code signs in; the house has not let them in yet: their name next.
    assert!(press(&mut stage, &look, "Six digits"));
    typed(&mut stage, "123456");
    assert!(press(&mut stage, &look, "Continue") && until(&mut stage, "Your Name"));
    assert!(!desk.kept.guest() && step().0 == "name" && Way::first_of(desk, true) == "resume");
    // Their name, then their username: the one Phiora gave, and a field to change it.
    assert!(press(&mut stage, &look, "Your name"));
    typed(&mut stage, "Noor");
    assert!(press(&mut stage, &look, "Continue"));
    lay(&mut stage);
    let text = shown(&stage, &look);
    assert!(text.contains(&"Your Username".to_string()) && text.contains(&"@noor.hale".to_string()) && step().0 == "username", "{text:?}");
    // One that is taken is refused in Phiora's words, and the step stays.
    assert!(press(&mut stage, &look, "Change it"));
    typed(&mut stage, "taken");
    assert!(press(&mut stage, &look, "Continue"));
    lay(&mut stage);
    let text = shown(&stage, &look);
    assert!(text.contains(&"That handle is taken.".to_string()) && !text.contains(&"Preview".to_string()), "{text:?}");
    // Another is theirs from then on (the button let the keys go: the
    // field is pressed to have them again).
    assert!(press(&mut stage, &look, "taken"));
    (0..5).for_each(|_| _ = stage.send(&PEvent::KeyDown(PEvent::BACKSPACE)));
    typed(&mut stage, "noor2");
    assert!(press(&mut stage, &look, "Continue"));
    lay(&mut stage);
    assert!(shown(&stage, &look).contains(&"Preview".to_string()) && desk.kept.me()["handle"] == serde_json::json!("noor2") && step().0 == "preview");
    // Welcome back carries on at the step kept.
    go(&mut stage, "resume");
    assert!(press(&mut stage, &look, "Carry on"));
    stage.tick();
    lay(&mut stage);
    assert!(shown(&stage, &look).contains(&"Preview".to_string()));
    // Confirmed, on the list: nothing to come back to.
    assert!(press(&mut stage, &look, "Looks good"));
    lay(&mut stage);
    assert!(press(&mut stage, &look, "Open phiogy"));
    stage.tick();
    lay(&mut stage);
    assert_eq!((step(), Way::first_of(desk, true)), ((String::new(), String::new()), "waiting"));
}
