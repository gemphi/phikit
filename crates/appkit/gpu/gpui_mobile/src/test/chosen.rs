//! Files chosen on a phone: the system's picker hands each over once,
//! each is copied into the app's folder, and the question that waited
//! is answered by the copies' paths, as a desk's dialog would answer.

use futures::channel::oneshot;

use crate::chosen::{answer, bring, wait};

/// What the picker hands over: each file's bytes and its name.
fn files(chosen: &[(&'static [u8], &str)]) -> Vec<(&'static [u8], String)> {
    chosen.iter().map(|(bytes, name)| (*bytes, name.to_string())).collect()
}

/// One test, as the question waiting is the process's one.
#[test]
fn files_chosen_are_copied_in_and_answer_the_question_by_their_paths() {
    let folder = std::env::temp_dir().join(format!("gpui_mobile-chosen-{}", std::process::id()));
    let asked = |folder: &std::path::Path| {
        let (sender, mut receiver) = oneshot::channel();
        wait(sender, folder.to_path_buf());
        move || receiver.try_recv().expect("the question is still there").expect("an answer was given").expect("no error")
    };

    // One chosen: copied under its own name, and that path is the answer.
    let mut said = asked(&folder);
    answer(files(&[(b"first", "IMG_0001.jpg")]));
    let first = folder.join("IMG_0001.jpg");
    assert_eq!(said(), Some(vec![first.clone()]));
    assert_eq!(std::fs::read(&first).unwrap(), b"first");

    // Several at once, of any kind: each copied, in the order chosen; a
    // name already taken is numbered, and the first copy is not written over.
    let mut said = asked(&folder);
    answer(files(&[(b"clip", "VID_0002.mp4"), (b"second", "IMG_0001.jpg"), (b"notes", "plan.pdf")]));
    assert_eq!(said(), Some(vec![folder.join("VID_0002.mp4"), folder.join("IMG_0001 (2).jpg"), folder.join("plan.pdf")]));
    assert_eq!(std::fs::read(folder.join("plan.pdf")).unwrap(), b"notes");
    assert_eq!(std::fs::read(&first).unwrap(), b"first");

    // Nothing chosen: nothing, and nothing copied.
    let mut said = asked(&folder);
    answer(files(&[]));
    assert_eq!(said(), None);

    // A second question before the first is answered: the first hears nothing was chosen.
    let (sender, mut before) = oneshot::channel();
    wait(sender, folder.clone());
    let mut said = asked(&folder);
    assert!(before.try_recv().is_err(), "the question that was put aside is let go");
    answer(files(&[(b"third", "cat.png")]));
    assert_eq!(said(), Some(vec![folder.join("cat.png")]));

    // An answer with no question waiting is let go.
    answer(files(&[(b"late", "late.png")]));
    assert!(!folder.join("late.png").exists());

    let aside = std::env::temp_dir().join(format!("gpui_mobile-chosen-done-{}", std::process::id()));
    std::fs::rename(&folder, aside).unwrap();
}

#[test]
fn a_name_with_folders_in_it_never_writes_outside_the_folder() {
    let folder = std::env::temp_dir().join(format!("gpui_mobile-bring-{}", std::process::id()));
    let to = bring(&mut &b"x"[..], &folder, "../../escape.png").unwrap();
    assert_eq!(to, folder.join("escape.png"));
    // No name at all: one of the app's.
    let to = bring(&mut &b"y"[..], &folder, "").unwrap();
    assert_eq!(to, folder.join("chosen"));
    let aside = std::env::temp_dir().join(format!("gpui_mobile-bring-done-{}", std::process::id()));
    std::fs::rename(&folder, aside).unwrap();
}
