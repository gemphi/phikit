use serde_json::{Value, json};

use crate::service::PRoom;

/// What a server answers for a room: two messages, who wrote them, and
/// what was done to them.
fn answer() -> String {
    json!({
        "key": "club/lobby", "kind": "host", "can": ["see", "write"], "stamp": "1.0.0",
        "message": [
            { "id": "m1", "by": "acct_ana", "at": 1764000000000u64, "text": "Morning all" },
            { "id": "m2", "by": "acct_ben", "at": 1764000001000u64, "text": "Hi Ana", "reply": "m1" }
        ],
        "mark": {
            "m1": { "mark": { "heart": { "n": 2, "mine": true }, "star": { "n": 1, "mine": true } }, "vote": { "count": [], "mine": [] }, "pin": true },
            "a01": { "mark": { "heart": { "n": 3, "mine": false } }, "vote": { "count": [], "mine": [] } }
        },
        "people": [{ "id": "acct_ana", "name": "Ana" }, { "id": "acct_ben", "name": "Ben" }]
    })
    .to_string()
}

#[test]
fn a_room_s_answer_is_its_messages_by_who_wrote_them_and_what_was_done_to_them() {
    let room = PRoom::default();
    let heard = room.heard(&answer()).expect("a room's answer");
    let row = |at: usize, field: &str| heard.said[at][field].clone();
    assert_eq!((row(0, "ref"), row(0, "ownerId"), row(0, "authorName"), row(0, "text")), (json!("m1"), json!("acct_ana"), json!("Ana"), json!("Morning all")));
    assert_eq!((row(1, "authorName"), row(1, "reply"), row(1, "at")), (json!("Ben"), json!("m1"), json!(1764000001000u64)));
    // An answer that says nothing changed is no room's.
    assert!(room.heard(r#"{ "same": true, "stamp": "1.0.0" }"#).is_none());
}

#[test]
fn marks_count_everybody_but_the_person_and_pins_are_the_room_s() {
    let room = PRoom::default();
    let done = room.heard(&answer()).expect("a room's answer").done;
    // The person's own like and star are theirs: only the others' are counted.
    assert_eq!(room.marked(&done, "m1"), vec![("heart".to_string(), 1)]);
    assert_eq!(room.marked(&done, "a01"), vec![("heart".to_string(), 3)]);
    assert!(room.marked(&done, "nobody").is_empty());
    assert_eq!((room.pinned(&done, "m1"), room.pinned(&done, "a01")), (Some(true), None));
}

#[test]
fn saying_marking_and_pinning_are_asked_of_the_room_s_own_paths() {
    let room = PRoom::default();
    let body = |text: &str| serde_json::from_str::<Value>(text).expect("a body");
    let (path, said) = room.say("club/lobby", "m9", "Hello", "m1");
    assert_eq!((path.as_str(), body(&said)), ("/room/club/lobby", json!({ "ref": "m9", "text": "Hello", "reply": "m1" })));
    // Answering nobody sends no answer.
    assert_eq!(body(&room.say("club/lobby", "m10", "Hi", "").1), json!({ "ref": "m10", "text": "Hi" }));
    let (path, given) = room.give("club/lobby", "m1", "heart", true);
    assert_eq!((path.as_str(), body(&given)), ("/room/club/lobby/mark", json!({ "message": "m1", "icon": "heart", "on": true })));
    let (path, pinned) = room.pin("club/lobby", "m1", false);
    assert_eq!((path.as_str(), body(&pinned)), ("/room/club/lobby/pin", json!({ "message": "m1", "on": false })));
}

#[test]
fn the_hosts_somebody_made_are_read_and_made_on_the_app_s_own_path() {
    let room = PRoom::default();
    assert_eq!(room.read("club/lobby"), "/room/club/lobby");
    assert_eq!(room.mine("club"), "/host/club");
    let made = room.made(r#"{ "in": [], "out": [], "made": [{ "id": "mbook", "group": { "label": "Book club" } }] }"#);
    assert_eq!(made[0]["group"]["label"], json!("Book club"));
    assert!(room.made("not an answer").is_empty());
    let host = json!({ "group": { "id": "mbook" }, "room": {} });
    assert_eq!(room.make("club", &host), ("/host/club".to_string(), host.to_string()));
}
