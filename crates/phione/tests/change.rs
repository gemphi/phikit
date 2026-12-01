//! The mail server changed while Phione runs: only with the
//! administrators' word, only within `data/change.tsv`, tried before it
//! is kept, the file before it kept beside it.

mod fake;

use std::net::TcpListener;

use fake::{ADMIN, PASS, WORD, ask, fake, folder, set_with};
use phione::Door;

/// Rows that let a test name a server on this machine, plainly, on any port.
fn near(port: u16) -> String {
    format!("near\tyes\nsecurity\tnone\nport\t{port}")
}

#[test]
fn seeing_and_changing_need_the_administrators_word() {
    let door = Door::open(set_with(25, "", Some(folder("word")))).unwrap();
    assert_eq!(ask(&door, "GET /set/mail", WORD, "").0, 401);
    assert_eq!(ask(&door, "PUT /set/mail", WORD, r#"{"port":587}"#).0, 401);
    let (status, seen) = ask(&door, "GET /set/mail", ADMIN, "");
    assert_eq!(status, 200, "{seen}");
    assert!(seen.contains(r#""password":true"#) && !seen.contains(PASS), "{seen}");
}

#[test]
fn a_change_outside_the_limits_is_refused_and_nothing_is_kept() {
    let over = folder("limits");
    let door = Door::open(set_with(25, "", Some(over.clone()))).unwrap();
    // Each change is a whole good one but for the one row named.
    let good = [("host", "\"smtp.example.com\""), ("port", "465"), ("security", "\"tls\"")];
    let bad = [("host", "\"127.0.0.1\""), ("host", "\"localhost\""), ("host", "\"10.0.0.5\""), ("host", "\"smtp.example.com\\r\\nrow\""), ("port", "25"), ("security", "\"none\""), ("wait", "600"), ("evil", "\"1\"")];
    for (row, value) in bad {
        let rows: Vec<String> = good.iter().filter(|(name, _)| *name != row).map(|(name, value)| format!("\"{name}\":{value}")).chain([format!("\"{row}\":{value}")]).collect();
        let change = format!("{{{}}}", rows.join(","));
        let (status, said) = ask(&door, "PUT /set/mail", ADMIN, &change);
        assert_eq!(status, 400, "{change}: {said}");
        assert!(said.contains(row), "{change}: {said}");
    }
    assert!(!over.join("mail.tsv").exists());
}

#[test]
fn a_change_is_tried_then_kept_and_the_next_letter_goes_through_it() {
    let (old, _) = fake("PLAIN", 235);
    let (new, told) = fake("PLAIN", 235);
    let over = folder("kept");
    std::fs::write(over.join("mail.tsv"), "host\tsmtp.before.example\n").unwrap();
    let door = Door::open(set_with(old, &near(new), Some(over.clone()))).unwrap();
    let change = format!(r#"{{"port":{new},"from":"Phiogy <new@phiogy.com>","mailbox":"new@phiogy.com","password":"new-password"}}"#);
    let (status, said) = ask(&door, "PUT /set/mail", ADMIN, &change);
    assert_eq!(status, 200, "{said}");
    let tried = told.recv().unwrap();
    assert!(tried[1].starts_with("AUTH PLAIN") && tried.last().unwrap() == "QUIT", "{tried:?}");
    let kept = std::fs::read_to_string(over.join("mail.tsv")).unwrap();
    assert!(kept.contains(&format!("port\t{new}\n")) && kept.contains("mailbox\tnew@phiogy.com\n"), "{kept}");
    let before = std::fs::read_dir(&over).unwrap().flatten().filter(|file| file.file_name().to_string_lossy().starts_with("mail.tsv.")).count();
    assert_eq!(before, 1, "the file before is kept beside it");
    let letter = r#"{"to":"noor@example.com","subject":"Your code","text":"123456"}"#;
    assert_eq!(ask(&door, "POST /mail", WORD, letter).0, 200);
    assert_eq!(told.recv().unwrap()[2], "MAIL FROM:<new@phiogy.com>");
}

#[test]
fn a_change_that_does_not_sign_in_is_not_kept() {
    let (old, _) = fake("PLAIN", 235);
    let nobody = TcpListener::bind("127.0.0.1:0").unwrap().local_addr().unwrap().port();
    let over = folder("untried");
    let door = Door::open(set_with(old, &near(nobody), Some(over.clone()))).unwrap();
    let (status, said) = ask(&door, "PUT /set/mail", ADMIN, &format!(r#"{{"port":{nobody}}}"#));
    assert_eq!(status, 502, "{said}");
    assert!(!over.join("mail.tsv").exists());
    let (_, seen) = ask(&door, "GET /set/mail", ADMIN, "");
    assert!(seen.contains(&format!(r#""port":{old}"#)), "{seen}");
}

#[test]
fn with_no_folder_a_change_is_refused() {
    let door = Door::open(set_with(25, "", None)).unwrap();
    assert_eq!(ask(&door, "PUT /set/mail", ADMIN, r#"{"port":587}"#).0, 409);
}
