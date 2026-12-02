//! Phione's letters against a mail server on this machine that answers as
//! GoDaddy's does (hello, sign in, from, to, the letter, goodbye) and
//! keeps everything it was told.

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use phione::{Door, Fault, Letter, Set, smtp};

mod fake;
use fake::{ADMIN, PASS, USER, WORD, ask, fake, set_with};

fn set(port: u16) -> Set {
    set_with(port, "", None)
}

fn code_letter() -> Letter {
    Letter::new("Phiogy <hello@phiogy.com>", "noor@example.com", "Your Phiogy code: 123456", "Hi Noor,\n\nYour code is 123456.\n").unwrap()
}

/// The words of a written letter, out of their base64.
fn words(letter: &str) -> String {
    let body: String = letter.split("\r\n\r\n").nth(1).unwrap().split_whitespace().collect();
    String::from_utf8(STANDARD.decode(body).unwrap()).unwrap()
}

#[test]
fn a_letter_goes_out_signed_in_as_the_mailbox() {
    let (port, told) = fake("PLAIN LOGIN", 235);
    smtp::send(&set(port).mail, &code_letter(), "t1").unwrap();
    let heard = told.recv().unwrap();
    assert_eq!(heard[0], "EHLO phiogy.com");
    assert_eq!(heard[1], format!("AUTH PLAIN {}", STANDARD.encode(format!("\0{USER}\0{PASS}"))));
    assert_eq!(heard[2], "MAIL FROM:<hello@phiogy.com>");
    assert_eq!(heard[3], "RCPT TO:<noor@example.com>");
    let letter = &heard[5];
    assert!(letter.contains("From: Phiogy <hello@phiogy.com>\r\n"), "{letter}");
    assert!(letter.contains("Subject: Your Phiogy code: 123456\r\n"), "{letter}");
    assert!(letter.contains("Message-ID: <t1@phiogy.com>\r\n"), "{letter}");
    assert_eq!(words(letter), "Hi Noor,\r\n\r\nYour code is 123456.\r\n");
}

#[test]
fn a_server_that_offers_only_login_is_signed_in_to_by_login() {
    let (port, told) = fake("LOGIN", 235);
    smtp::send(&set(port).mail, &code_letter(), "t2").unwrap();
    let heard = told.recv().unwrap();
    assert_eq!(&heard[1..4], ["AUTH LOGIN".to_string(), STANDARD.encode(USER), STANDARD.encode(PASS)]);
}

#[test]
fn a_refused_sign_in_says_what_the_server_said_and_never_the_password() {
    let (port, _told) = fake("PLAIN", 535);
    let fault = smtp::send(&set(port).mail, &code_letter(), "t3").unwrap_err();
    assert!(matches!(fault, Fault::Refused { code: 535, .. }), "{fault}");
    assert!(!fault.to_string().contains(PASS) && !fault.to_string().contains(&STANDARD.encode(PASS)));
}

#[test]
fn a_password_never_goes_plain_to_another_machine() {
    let mut mail = set(25).mail;
    mail.host = "smtp.example.com".to_string();
    assert!(matches!(smtp::send(&mail, &code_letter(), "t4"), Err(Fault::Open)));
}

#[test]
fn a_letter_cannot_add_a_header_or_a_second_address() {
    assert!(Letter::new(USER, "noor@example.com\r\nBcc: all@example.com", "Hi", "Words").is_none());
    assert!(Letter::new(USER, "noor@example.com, all@example.com", "Hi", "Words").is_none());
    assert!(Letter::new(USER, "noor", "Hi", "Words").is_none());
    assert!(Letter::new(USER, "noor@example.com", " ", "Words").is_none());
    let letter = Letter::new(USER, "noor@example.com", "Hi\r\nBcc: all@example.com", "Words").unwrap().write(chrono::Utc::now(), "t5");
    assert!(!letter.contains("\r\nBcc:"), "{letter}");
}

#[test]
fn a_subject_outside_ascii_is_an_encoded_word() {
    let letter = Letter::new(USER, "noor@example.com", "Bienvenue à Phiogy", "Salut").unwrap().write(chrono::Utc::now(), "t6");
    assert!(letter.contains(&format!("Subject: =?UTF-8?B?{}?=\r\n", STANDARD.encode("Bienvenue à Phiogy"))), "{letter}");
}

#[test]
fn the_door_takes_phioras_letters_only_with_the_word() {
    let (port, told) = fake("PLAIN", 235);
    let door = Door::open(set(port)).unwrap();
    let letter = r#"{"from":"Someone <boss@elsewhere.com>","to":"noor@example.com","subject":"Your Phiogy code: 123456","text":"Your code is 123456.","code":"123456"}"#;
    assert_eq!(ask(&door, "POST /mail", "wrong", letter).0, 401);
    assert_eq!(ask(&door, "POST /mail", ADMIN, letter).0, 401, "the administrators' word is not Phiora's");
    assert_eq!(ask(&door, "GET /health", WORD, "").0, 200);
    assert_eq!(ask(&door, "GET /nothing", WORD, "").0, 404);
    assert_eq!(ask(&door, "POST /mail", WORD, r#"{"to":"noor"}"#).0, 400);
    let (status, said) = ask(&door, "POST /mail", WORD, letter);
    assert_eq!(status, 200, "{said}");
    let heard = told.recv().unwrap();
    assert_eq!(heard[2], "MAIL FROM:<hello@phiogy.com>", "a from that is not the mailbox is not believed");
    assert!(heard[5].contains("From: Phiogy <hello@phiogy.com>\r\n"), "{}", heard[5]);
}

#[test]
fn a_letter_phiora_names_goes_in_its_look_its_values_escaped() {
    let (port, told) = fake("PLAIN", 235);
    let door = Door::open(set(port)).unwrap();
    let letter = r#"{"to":"noor@example.com","subject":"Reset your Phiogy password","text":"Hello Noor,","look":"reset","values":{"app":"Phiogy","name":"Noor <b>","email":"noor@example.com","link":"https://phiogy.com/?phi_reset=1&x=2","minutes":30}}"#;
    let (status, said) = ask(&door, "POST /mail", WORD, letter);
    assert_eq!(status, 200, "{said}");
    let heard = told.recv().unwrap();
    let sent = &heard[5];
    let look = sent.split("Content-Type: text/html; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n").nth(1).expect("the letter's look beside its words");
    let look: String = look.split("\r\n--").next().unwrap().split_whitespace().collect();
    let look = String::from_utf8(STANDARD.decode(look).unwrap()).unwrap();
    assert!(look.contains("Choose a new password") && look.contains("30 minutes"), "the reset letter, filled");
    assert!(look.contains("Hello Noor &lt;b&gt;,") && !look.contains("<b>"), "a name is shown, never read as HTML");
    assert!(look.contains("phi_reset=1&amp;x=2"), "a link keeps its parts");
    assert!(sent.contains("Subject: Reset your Phiogy password\r\n"), "the subject from the same rows: {sent}");
    let said = sent.split("Content-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n").nth(1).unwrap();
    let said: String = said.split("\r\n--").next().unwrap().split_whitespace().collect();
    let said = String::from_utf8(STANDARD.decode(said).unwrap()).unwrap();
    assert!(said.contains("Hello Noor <b>,") && said.contains("Choose a new password: https://phiogy.com/?phi_reset=1&x=2"), "the words from the same rows, as written: {said}");
    assert!(said.contains("30 minutes") && !said.contains("{"), "{said}");
    let plain = r#"{"to":"noor@example.com","subject":"Hello","text":"Hello."}"#;
    assert_eq!(ask(&door, "POST /mail", WORD, plain).0, 200);
    assert!(!told.recv().unwrap()[5].contains("text/html"), "a letter that names no look goes as words alone");
}

#[test]
fn with_no_word_set_nobody_is_answered() {
    let mut set = set(25);
    set.serve.key.clear();
    let door = Door::open(set).unwrap();
    assert_eq!(ask(&door, "GET /health", "", "").0, 401);
}
