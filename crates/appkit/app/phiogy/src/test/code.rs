//! The sign-in: one screen with no tabs, one line a step - a username or an email, then the six-digit code mailed -
//! and, for one the code made an account for, the name and handle with an invitation code where they have one; a
//! member is in. No password anywhere. Asked of something that answers as Phiora does with Phione beside it on this machine, which
//! hands the code back; nobody's real address is used.

use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpListener;
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};

use appkit::pui::PApp;
use appkit::pui::core::{PEvent, PMark, PMode, PPoint, PSheet, PSize};
use appkit::pui::window::{PDeed, PStage};
use appkit::theme::{PLook, PTheme};

use super::tools::typed;
use super::{AT, DESK, HAND, drawn, shown, site, ticked};
use crate::Phiogy;
use crate::kept::Kept;
use crate::part::signin::SIGNIN;
use crate::part::standing::STANDING;
use crate::phiora::Phiora;

const GUEST: &str = r#"{"id":"guest_1","name":"Guest","handle":null,"guest":true,"canDemo":false}"#;
const DEMO: &str = r#"{"id":"guest_1","name":"Guest","handle":null,"guest":true,"canDemo":true}"#;
const NEW: &str = r#"{"id":"guest_1","name":"noor","handle":"noor","guest":false,"canDemo":false}"#;
const NAMED: &str = r#"{"id":"guest_1","name":"Noor Hale","handle":"noor.hale","guest":false,"canDemo":false}"#;
const WRONG: &str = r#"{"error":"code","message":"That code is wrong or has run out."}"#;
const NOT_IT: &str = r#"{"error":"code","message":"That invitation code is not right."}"#;

/// What the test Phiora is like: whether it hands codes back, and whether it lets anyone be its members to try things.
#[derive(Clone, Copy, Default)]
struct Like {
    show: bool,
    demo: bool,
}

/// Something that answers as Phiora does with Phione beside it: a code asked for (handed back where `show`; mailed to
/// an email, and to a handle nothing), taken when it is `482913` (the account made) or `777777` (a member's, who is
/// in), a name and handle given, an invitation code `12345678` used, and the person asking to join. Where it listens,
/// and every body sent.
fn phiora(like: Like) -> (String, Arc<Mutex<Vec<String>>>) {
    serve(TcpListener::bind("127.0.0.1:0").expect("a port"), like)
}

fn serve(door: TcpListener, like: Like) -> (String, Arc<Mutex<Vec<String>>>) {
    let at = door.local_addr().expect("where it is").to_string();
    let (signed, named, member, heard) = (Arc::new(AtomicBool::new(false)), Arc::new(AtomicBool::new(false)), Arc::new(AtomicBool::new(false)), Arc::new(Mutex::new(Vec::new())));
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
            let me = match (signed.load(Ordering::SeqCst), named.load(Ordering::SeqCst), like.demo) {
                (true, true, _) => NAMED,
                (true, false, _) => NEW,
                (false, _, true) => DEMO,
                (false, _, false) => GUEST,
            };
            let (status, said) = match path {
                "/me" => ("200 OK", me.to_string()),
                "/access" if member.load(Ordering::SeqCst) => ("200 OK", r#"{"state":"in"}"#.to_string()),
                "/access" if signed.load(Ordering::SeqCst) => ("200 OK", r#"{"state":"asked"}"#.to_string()),
                // An email is mailed a code; a handle with no address is answered the same and sent none.
                "/auth/code" => {
                    let wait = Some(r#","wait":45,"life":600"#).filter(|_| body.contains('@')).unwrap_or_default();
                    let shown = match body.contains("kai") {
                        true => r#","devCode":"777777""#,
                        false => r#","devCode":"482913""#,
                    };
                    let code = Some(shown).filter(|_| like.show).unwrap_or_default();
                    ("200 OK", format!(r#"{{"ok":true{wait}{code}}}"#))
                }
                "/auth/code/take" if body.contains("482913") => {
                    signed.store(true, Ordering::SeqCst);
                    ("200 OK", NEW.replace('}', r#","new":true}"#))
                }
                "/auth/code/take" if body.contains("777777") => {
                    [&signed, &member, &named].into_iter().for_each(|one| one.store(true, Ordering::SeqCst));
                    ("200 OK", NAMED.to_string())
                }
                "/auth/code/take" => ("400 Bad Request", WRONG.to_string()),
                "/auth/profile" => {
                    named.store(true, Ordering::SeqCst);
                    ("200 OK", NAMED.to_string())
                }
                "/access/redeem" if body.contains("12345678") => ("200 OK", r#"{"state":"in"}"#.to_string()),
                "/access/redeem" => ("400 Bad Request", NOT_IT.to_string()),
                "/auth/demo-user" if like.demo => ("200 OK", r#"[{"id":"u_ada","name":"Ada Vale","handle":"ada.vale"}]"#.to_string()),
                _ => ("404 Not Found", "{}".to_string()),
            };
            let answer = format!("HTTP/1.1 {status}\r\nSet-Cookie: phi_sid=test; Path=/\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{said}", said.len());
            _ = reader.get_mut().write_all(answer.as_bytes());
        }
    });
    (at, heard)
}

/// The sign-in open, that size, in a window whose documents are that Phiora's; drawn once, so its line has the keys.
fn gate(at: &str, size: PSize) -> (Phiogy, PStage, Rc<PLook>) {
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(None, Some(Phiora::at(at))));
    let mut stage = app.stage();
    stage.lay(size, PMode::of_width(size.width));
    assert!(stage.window.apply(&PDeed::Open(SIGNIN.to_string())));
    stage.lay(size, PMode::of_width(size.width));
    _ = shown(&stage, &look);
    (app, stage, look)
}

/// The page asks on a thread of its own: it is ticked until that is shown (or a while passed), and drawn.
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
    stage.send(&PEvent::PointerDown(at.unwrap_or_else(|| panic!("{wanted} on the sign-in: {:?}", shown(stage, look)))))
}

#[test]
fn one_new_is_an_email_six_digits_then_a_name_and_handle_and_without_a_code_waits_to_be_let_in() {
    let (at, heard) = phiora(Like { show: true, demo: false });
    let (app, mut stage, look) = gate(&at, DESK);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    // One screen: its heading, one line for a username or an email, Send me a code; no tabs, no phone, no password.
    let text = shown(&stage, &look);
    let wanted = [word("signin.title"), word("signin.login.hint"), word("signin.send")];
    assert!(wanted.iter().all(|one| text.contains(one)), "{text:?}");
    assert!(!text.iter().any(|line| ["password", "phone", "join"].iter().any(|no| line.to_lowercase().contains(no))), "{text:?}");
    // The email is typed with no press: the line has the keys as the page opens.
    typed(&mut stage, "noor@example.com");
    assert!(press(&mut stage, &look, &word("signin.send")));
    let sent = desk.text.fill("signin.sent", "to", "noor@example.com");
    let text = answer_of(&mut stage, &look, &sent);
    assert!(text.contains(&word("signin.check")) && text.contains(&sent) && text.contains("482913"), "{text:?}");
    // The code, handed back on this machine, is in its line: Enter goes on.
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    let text = answer_of(&mut stage, &look, &word("signin.name.head"));
    assert!(!desk.kept.guest(), "the code made the account");
    // The account is new: the name and handle it goes by, what Phiora made of the address to begin with, and the invitation code.
    let wanted = [word("signin.name.head"), word("signin.name.label"), word("signin.handle.label"), word("signin.invite.label"), "noor".to_string(), word("signin.nocode"), word("signin.go.join")];
    assert!(wanted.iter().all(|one| text.contains(one.as_str())), "{text:?}");
    // The name has the keys: it is typed afresh, the handle given, and Join with no code.
    (0..4).for_each(|_| _ = stage.send(&PEvent::KeyDown(PEvent::BACKSPACE)));
    typed(&mut stage, "Noor Hale");
    assert!(press(&mut stage, &look, &word("signin.go.join")));
    // No invitation code: they wait, and the page that says where they stand is in front.
    ticked(&mut stage, |stage| stage.window.modal() == Some(STANDING));
    assert_eq!(stage.window.modal(), Some(STANDING));
    let heard = heard.lock().expect("the bodies").join("\n");
    assert!(heard.contains(r#""login":"noor@example.com""#) && heard.contains(r#""code":"482913""#) && heard.contains(r#""name":"Noor Hale""#) && heard.contains(r#""handle":"noor""#), "{heard}");
    assert!(!heard.contains("password"), "{heard}");
}

#[test]
fn an_invitation_code_that_is_not_right_is_said_in_phioras_words_and_the_name_step_stays() {
    let (at, _) = phiora(Like { show: true, demo: false });
    let (app, mut stage, look) = gate(&at, HAND);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    typed(&mut stage, "noor@example.com");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)), "Enter on the address asks for a code");
    answer_of(&mut stage, &look, "482913");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    answer_of(&mut stage, &look, &word("signin.name.head"));
    assert!(press(&mut stage, &look, &word("signin.invite.hint")));
    typed(&mut stage, "87654321");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)), "Enter on the code joins");
    let text = answer_of(&mut stage, &look, "That invitation code is not right.");
    assert!(text.contains("That invitation code is not right.") && text.contains(&word("signin.name.head")), "{text:?}");
    assert_eq!(stage.window.modal(), Some(SIGNIN));
}

#[test]
fn a_members_code_lets_them_straight_in() {
    let (at, heard) = phiora(Like { show: true, demo: false });
    let (app, mut stage, look) = gate(&at, DESK);
    let desk = app.desk();
    typed(&mut stage, "kai@example.com");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    answer_of(&mut stage, &look, "777777");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    // No name to give: a member is in, and the sign-in is put away.
    ticked(&mut stage, |stage| stage.window.modal() != Some(SIGNIN));
    assert!(stage.window.modal() != Some(SIGNIN) && stage.window.modal() != Some(STANDING) && !desk.kept.guest(), "{:?}", stage.window.modal());
    assert!(!heard.lock().expect("the bodies").join("\n").contains("/auth/profile"));
}

#[test]
fn a_username_is_told_only_that_a_code_may_be_on_its_way_and_a_wrong_code_is_phioras_words() {
    let (at, _) = phiora(Like::default());
    let (app, mut stage, look) = gate(&at, DESK);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    typed(&mut stage, "noor.hale");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    // A handle's address is never said, nor whether it has one.
    let text = answer_of(&mut stage, &look, &word("signin.sent.unsent"));
    assert!(text.contains(&word("signin.sent.unsent")) && !text.contains("{to}"), "{text:?}");
    // Six digits go on by themselves.
    typed(&mut stage, "111111");
    let text = answer_of(&mut stage, &look, "That code is wrong or has run out.");
    assert!(text.contains("That code is wrong or has run out.") && desk.kept.guest(), "{text:?}");
    // Change goes back to the username, as it was typed.
    assert!(press(&mut stage, &look, &word("signin.change")));
    assert!(shown(&stage, &look).contains(&"noor.hale".to_string()));
}

#[test]
fn paste_asks_the_screen_to_type_what_was_copied_into_the_line() {
    let (at, _) = phiora(Like::default());
    let (app, mut stage, look) = gate(&at, HAND);
    let paste = app.desk().text.get("signin.paste").to_string();
    // Pasting is the screen's errand, as copying is: the page only asks for it.
    assert!(press(&mut stage, &look, &paste));
    assert_eq!(stage.errand(), [PDeed::Paste]);
    _ = shown(&stage, &look);
    typed(&mut stage, "noor@example.com");
    assert!(shown(&stage, &look).join(" ").contains("noor@example.com"));
}

#[test]
fn while_a_code_is_on_its_way_the_line_lets_go_and_the_egg_breathes() {
    let (at, _) = phiora(Like::default());
    let (app, mut stage, look) = gate(&at, DESK);
    let desk = app.desk();
    typed(&mut stage, "slow@example.com");
    assert!(stage.send(&PEvent::KeyDown(PEvent::ENTER)));
    stage.tick();
    stage.lay(DESK, PMode::of_width(DESK.width));
    let mut sheet = PSheet::new(look.as_ref());
    stage.draw(&mut sheet);
    // No caret: no line has the keys, so a phone's keyboard goes away.
    assert!(sheet.caret.is_none(), "the line let go of the keys");
    // The wait is the house's egg, at the theme's height - not a ring of dots.
    let size = look.size("spin.size").unwrap_or_default();
    let egg = sheet.mark.iter().filter(|mark| matches!(mark, PMark::Icon { name, rect, .. } if name == "wait" && rect.size.width == size)).count();
    assert_eq!(egg, 1, "the egg, once");
    let text = answer_of(&mut stage, &look, &desk.text.get("signin.check").to_string());
    assert!(text.contains(&desk.text.fill("signin.sent", "to", "slow@example.com")), "{text:?}");
}

#[test]
fn demo_members_are_listed_only_where_phiora_says_it_is_a_demo() {
    let (at, _) = phiora(Like::default());
    let (app, stage, look) = gate(&at, DESK);
    let test = app.desk().text.get("signin.test").to_string();
    assert!(!shown(&stage, &look).contains(&test), "no demo, no test members");
    let (at, _) = phiora(Like { show: false, demo: true });
    let (app, mut stage, look) = gate(&at, DESK);
    let desk = app.desk();
    // The members are asked for once, on a thread of their own.
    ticked(&mut stage, |stage| shown(stage, &look).contains(&"Ada Vale".to_string()));
    let text = shown(&stage, &look);
    assert!(text.contains(&desk.text.get("signin.test").to_string()) && text.contains(&"@ada.vale".to_string()), "{text:?}");
}

#[test]
fn where_phiora_did_not_answer_a_line_says_so_and_try_again_finds_it_once_it_does() {
    // A port nothing listens on yet.
    let door = TcpListener::bind("127.0.0.1:0").expect("a port");
    let at = door.local_addr().expect("where").to_string();
    drop(door);
    let look = Rc::new(Phiogy::look(""));
    let app = Phiogy::holding(Rc::clone(&look), site(), Phiogy::board(), Ok(AT.to_string()), None).keeping(Kept::open(None, Some(Phiora::at(&at))));
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    let mut stage = app.stage();
    stage.lay(HAND, PMode::of_width(HAND.width));
    assert!(stage.window.apply(&PDeed::Open(SIGNIN.to_string())));
    stage.lay(HAND, PMode::of_width(HAND.width));
    let (text, line) = (shown(&stage, &look), shown(&stage, &look).join(" "));
    assert!(line.contains(&word("signin.off")) && text.contains(&word("signin.try")) && !text.contains(&word("signin.login.hint")), "{text:?}");
    // Phiora answers now: Try again finds it, and the tabs come.
    _ = serve(TcpListener::bind(&at).expect("the same port"), Like::default());
    assert!(press(&mut stage, &look, &word("signin.try")));
    let text = answer_of(&mut stage, &look, &word("signin.login.hint"));
    assert!(text.contains(&word("signin.send")) && desk.kept.at().is_some(), "{text:?}");
}
