//! What broke, kept: the steps a report tells of, the report itself, a
//! break written to the app's folder, and a report sent kept apart. The
//! steps and the catching are one for the whole program, so what uses
//! them is one test, in order.

use crate::pui::window::PDeed;
use crate::service::PCrash;

#[test]
fn a_report_says_what_broke_where_on_what() {
    let report: serde_json::Value = serde_json::from_str(&PCrash::report("phiogy", "0.1.0", "it broke", "src/room.rs:4", "one\ntwo")).unwrap();
    assert_eq!((report["app"].as_str(), report["what"].as_str(), report["where"].as_str()), (Some("phiogy"), Some("it broke"), Some("src/room.rs:4")));
    assert!(report["system"].as_str().is_some_and(|system| system.contains(std::env::consts::OS)));
    assert!(report["steps"].is_array() && report["at"].as_u64().is_some_and(|at| at > 0));
}

#[test]
fn the_last_steps_go_with_a_break_written_then_sent() {
    // Only the last steps are held.
    (0..200).for_each(|n| PCrash::step(format!("step {n}")));
    assert!(PCrash::steps().len() <= 64);
    // A deed is a step; an errand or a word, which can carry what was typed, is not.
    PCrash::deed(&PDeed::Open("signin".to_string()));
    PCrash::deed(&PDeed::Copy("a secret typed".to_string()));
    PCrash::deed(&PDeed::Tell("send a secret typed".to_string()));
    PCrash::deed(&PDeed::Show("rooms".to_string()));
    let step = PCrash::steps();
    assert!(step.contains(&"open signin".to_string()) && step.contains(&"show rooms".to_string()), "{step:?}");
    assert!(!step.iter().any(|step| step.contains("secret")), "{step:?}");
    // A break is written in the app's folder with the steps before it.
    let folder = std::env::temp_dir().join(format!("appkit-crash-{}", std::process::id()));
    PCrash::begin("phiogy", "0.1.0", &folder);
    assert!(std::thread::spawn(|| panic!("a test break")).join().is_err());
    let read = |path: &std::path::PathBuf| serde_json::from_str::<serde_json::Value>(&std::fs::read_to_string(path).unwrap()).unwrap();
    let ours: Vec<_> = PCrash::waiting(&folder).into_iter().filter(|path| read(path)["what"] == "a test break").collect();
    assert_eq!(ours.len(), 1, "{ours:?}");
    let report = read(&ours[0]);
    assert!(report["where"].as_str().is_some_and(|at| at.contains("crash.rs")), "{report}");
    assert!(report["steps"].as_array().unwrap().iter().any(|step| step == "show rooms"), "{report}");
    // Sent, it is kept apart and not sent again.
    assert!(PCrash::sent(&ours[0]));
    assert!(!PCrash::waiting(&folder).contains(&ours[0]));
    assert!(folder.join("crash").join("sent").join(ours[0].file_name().unwrap()).exists());
}
