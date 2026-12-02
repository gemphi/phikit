//! Signing in by a code mailed: the code goes out in a letter, works
//! once, a few wrong tries end it, it runs out, and an address waits
//! between codes and gets only so many an hour.

#[allow(dead_code)]
mod fake;

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use fake::{PASS, USER, WORD, ask, fake};
use phione::{Door, Set};
use serde_json::Value;

/// Phione sending through the fake on `port`, with `code` rows before the shipped code table.
fn door(port: u16, code: &str) -> Door {
    let given = |name: &str| match name {
        "PHI_MAIL_USER" => Some(USER.to_string()),
        "PHI_MAIL_PASS" => Some(PASS.to_string()),
        "PHI_MAIL_KEY" => Some(WORD.to_string()),
        _ => None,
    };
    let mail = format!("host\t127.0.0.1\nport\t{port}\nsecurity\tnone\nwait\t5");
    Door::open(Set::shipped(&[("serve.tsv", "port\t0"), ("mail.tsv", &mail), ("code.tsv", code)], &given, None)).unwrap()
}

/// The code in the letter the fake was handed last.
fn mailed(told: &std::sync::mpsc::Receiver<Vec<String>>) -> (String, String) {
    let heard = told.recv().unwrap();
    let letter = heard.iter().find(|said| said.contains("Subject:")).unwrap().clone();
    let words = letter.split("Content-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n").nth(1).unwrap();
    let body: String = words.split("\r\n--").next().unwrap().split_whitespace().collect();
    let words = String::from_utf8(STANDARD.decode(body).unwrap()).unwrap();
    let code = words.split_whitespace().find(|word| word.len() == 6 && word.chars().all(|c| c.is_ascii_digit())).unwrap().to_string();
    (letter, code)
}

fn take(door: &Door, to: &str, code: &str) -> u16 {
    ask(door, "POST /code/take", WORD, &format!(r#"{{"to":"{to}","code":"{code}"}}"#)).0
}

#[test]
fn a_code_is_mailed_and_works_once() {
    let (port, told) = fake("PLAIN LOGIN", 235);
    let door = door(port, "wait\t0");
    let (status, said) = ask(&door, "POST /code", WORD, r#"{"to":"Noor@Example.com","app":"Phiogy"}"#);
    assert_eq!(status, 200, "{said}");
    let said: Value = serde_json::from_str(&said).unwrap();
    assert!(said["code"].is_null(), "a code is never in the answer unless the table says show: {said}");
    assert_eq!(said["life"], 600);
    let (letter, code) = mailed(&told);
    assert!(letter.contains(&format!("Subject: Your Phiogy code: {code}\r\n")), "{letter}");
    assert!(letter.contains("To: Noor@Example.com\r\n"), "{letter}");
    let look = letter.split("Content-Type: text/html; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n").nth(1).expect("the letter's look beside its words");
    let look: String = look.split("\r\n--").next().unwrap().split_whitespace().collect();
    let look = String::from_utf8(STANDARD.decode(look).unwrap()).unwrap();
    assert!(look.contains(&code) && look.contains("Sign-in code") && look.contains("Noor@Example.com"), "the look holds the code, its name and the address");
    let unfilled = look.split('{').skip(1).any(|after| after.split_once('}').is_some_and(|(name, _)| !name.is_empty() && name.chars().all(|c| c.is_ascii_alphanumeric() || c == '.')));
    assert!(!unfilled, "nothing left unfilled in the look");
    assert_eq!(take(&door, "noor@example.com", &format!("{} {}", &code[..3], &code[3..])), 200, "any case, spaces allowed");
    assert_eq!(take(&door, "noor@example.com", &code), 400, "once only");
}

#[test]
fn wrong_tries_end_a_code() {
    let (port, told) = fake("PLAIN LOGIN", 235);
    let door = door(port, "wait\t0\ntries\t3");
    assert_eq!(ask(&door, "POST /code", WORD, r#"{"to":"kai@example.com"}"#).0, 200);
    let (_, code) = mailed(&told);
    let wrong = if code == "000000" { "111111" } else { "000000" };
    assert_eq!([take(&door, "kai@example.com", wrong), take(&door, "kai@example.com", wrong), take(&door, "kai@example.com", wrong)], [400; 3]);
    assert_eq!(take(&door, "kai@example.com", &code), 400, "after the last wrong try the right code no longer works");
    assert_eq!(take(&door, "other@example.com", &code), 400, "a code is the address's own");
}

#[test]
fn a_code_runs_out() {
    let (port, told) = fake("PLAIN LOGIN", 235);
    let door = door(port, "wait\t0\nlife\t1");
    assert_eq!(ask(&door, "POST /code", WORD, r#"{"to":"ines@example.com"}"#).0, 200);
    let (_, code) = mailed(&told);
    std::thread::sleep(std::time::Duration::from_millis(1100));
    assert_eq!(take(&door, "ines@example.com", &code), 400);
}

#[test]
fn an_address_waits_between_codes_and_gets_so_many_an_hour() {
    let (port, _told) = fake("PLAIN LOGIN", 235);
    let waiting = door(port, "");
    assert_eq!(ask(&waiting, "POST /code", WORD, r#"{"to":"sam@example.com"}"#).0, 200);
    let (status, said) = ask(&waiting, "POST /code", WORD, r#"{"to":"sam@example.com"}"#);
    assert_eq!(status, 429, "{said}");
    assert!(said.contains("seconds"), "{said}");
    let counted = door(port, "wait\t0\nhour\t2");
    let status: Vec<u16> = (0..3).map(|_| ask(&counted, "POST /code", WORD, r#"{"to":"sam@example.com"}"#).0).collect();
    assert_eq!(status, [200, 200, 429]);
}

#[test]
fn a_code_shown_only_where_the_table_says_and_never_without_the_word() {
    let (port, _told) = fake("PLAIN LOGIN", 235);
    let door = door(port, "wait\t0\nshow\tyes");
    let said: Value = serde_json::from_str(&ask(&door, "POST /code", WORD, r#"{"to":"dev@example.com"}"#).1).unwrap();
    let code = said["code"].as_str().unwrap().to_string();
    assert_eq!(take(&door, "dev@example.com", &code), 200);
    assert_eq!(ask(&door, "POST /code", "", r#"{"to":"dev@example.com"}"#).0, 401);
    assert_eq!(ask(&door, "POST /code/take", "", r#"{"to":"dev@example.com","code":"1"}"#).0, 401);
    assert_eq!(ask(&door, "POST /code", WORD, r#"{"to":"a@b.c\r\nBcc: x@y.z"}"#).0, 400);
}

#[test]
fn a_letter_the_mail_server_refuses_leaves_no_code() {
    let (port, _told) = fake("PLAIN LOGIN", 535);
    let door = door(port, "wait\t0");
    assert_eq!(ask(&door, "POST /code", WORD, r#"{"to":"noor@example.com"}"#).0, 502);
    assert_eq!(ask(&door, "POST /code", WORD, r#"{"to":"noor@example.com"}"#).0, 502, "a failed letter is not counted as a wait");
}
