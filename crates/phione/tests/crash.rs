//! An app's crash report, kept by day: only with Phiora's word, only the
//! words `data/crash.tsv` names, each cut to its most, and read back the
//! newest first.

#[allow(dead_code)]
mod fake;

use std::path::PathBuf;

use fake::{ADMIN, WORD, ask, folder};
use phione::{Door, Set};
use serde_json::Value;

/// Phione keeping reports under `over`, with `crash` rows before the shipped crash table.
fn door(crash: &str, over: Option<PathBuf>) -> Door {
    let given = |name: &str| match name {
        "PHI_MAIL_KEY" => Some(WORD.to_string()),
        "PHI_MAIL_ADMIN_KEY" => Some(ADMIN.to_string()),
        _ => None,
    };
    Door::open(Set::shipped(&[("serve.tsv", "port\t0"), ("crash.tsv", crash)], &given, over)).unwrap()
}

fn report(steps: usize) -> String {
    let step: Vec<String> = (1..=steps).map(|n| format!("\"open {n}\"")).collect();
    format!(
        r#"{{"app":"phiogy","version":"0.8.0","system":"windows x86_64","what":"index out of bounds\u0007","where":"src/part/room.rs:42","trace":"one\ntwo","at":1764547200,"steps":[{}],"who":{{"id":"u1","handle":"noor.hale","name":"Noor Hale","password":"never"}},"password":"never","typed":"never"}}"#,
        step.join(",")
    )
}

#[test]
fn a_report_is_kept_by_day_with_only_the_words_named() {
    let over = folder("crash-kept");
    let door = door("", Some(over.clone()));
    let (status, said) = ask(&door, "POST /crash", WORD, &report(70));
    assert_eq!(status, 200, "{said}");
    let (status, seen) = ask(&door, "GET /crash", WORD, "");
    assert_eq!(status, 200, "{seen}");
    let seen: Value = serde_json::from_str(&seen).unwrap();
    assert_eq!(seen["count"], 1);
    let kept = &seen["report"][0];
    assert_eq!(kept["app"], "phiogy");
    assert_eq!(kept["at"], "1764547200", "a number is kept as words");
    assert_eq!(kept["what"], "index out of bounds", "a control letter is a space, then trimmed");
    assert_eq!(kept["trace"], "one\ntwo", "a trace keeps its lines");
    assert_eq!(kept["who"]["handle"], "noor.hale");
    assert!(kept["who"].get("password").is_none() && kept.get("password").is_none() && kept.get("typed").is_none(), "{kept}");
    let step = kept["steps"].as_array().unwrap();
    assert_eq!((step.len(), step[0].as_str(), step[63].as_str()), (64, Some("open 7"), Some("open 70")), "the last 64 steps");
    assert!(kept["kept"].as_str().is_some_and(|at| at.contains('T')));
    let day = seen["day"].as_str().unwrap();
    assert!(over.join("crash").join(format!("{day}.jsonl")).exists());
    assert_eq!(seen["days"][0], day);
}

#[test]
fn only_phioras_word_hands_in_or_reads_reports() {
    let door = door("", Some(folder("crash-word")));
    assert_eq!(ask(&door, "POST /crash", "", &report(1)).0, 401);
    assert_eq!(ask(&door, "POST /crash", "wrong", &report(1)).0, 401);
    assert_eq!(ask(&door, "GET /crash", "", "").0, 401);
}

#[test]
fn a_server_row_comes_before_the_shipped_one() {
    let door = door("field.what\t5", Some(folder("crash-row")));
    assert_eq!(ask(&door, "POST /crash", WORD, &report(1)).0, 200);
    let seen: Value = serde_json::from_str(&ask(&door, "GET /crash", WORD, "").1).unwrap();
    assert_eq!(seen["report"][0]["what"], "index");
}

#[test]
fn a_full_day_a_wrong_day_and_no_folder_are_refused() {
    let full = door("day.most\t400", Some(folder("crash-full")));
    assert_eq!(ask(&full, "POST /crash", WORD, &report(1)).0, 200);
    let (status, said) = ask(&full, "POST /crash", WORD, &report(1));
    assert_eq!(status, 413, "{said}");
    assert_eq!(ask(&full, "GET /crash?day=../../etc", WORD, "").0, 400);
    assert_eq!(ask(&full, "GET /crash?day=2026-13-40", WORD, "").0, 400);
    let (status, seen) = ask(&full, "GET /crash?day=2020-01-01", WORD, "");
    assert_eq!(status, 200, "{seen}");
    assert!(seen.contains(r#""count":0"#), "{seen}");
    assert_eq!(ask(&full, "POST /crash", WORD, "[1,2]").0, 400);
    let nowhere = door("", None);
    assert_eq!(ask(&nowhere, "POST /crash", WORD, &report(1)).0, 409);
}
