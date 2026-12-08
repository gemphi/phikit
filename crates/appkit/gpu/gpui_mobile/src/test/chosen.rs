//! Files chosen on a phone: the system's picker hands each over once,
//! each answer's files are copied into a folder of their own in the
//! app's folder, under their own names, and the question that waited is
//! answered by the copies' paths, as a desk's dialog would answer.

use std::path::{Path, PathBuf};

use futures::channel::oneshot;

use crate::chosen::{answer, bring, wait};

/// What the picker hands over: each file's bytes and its name.
fn files(chosen: &[(&'static [u8], &str)]) -> Vec<(&'static [u8], String)> {
    chosen.iter().map(|(bytes, name)| (*bytes, name.to_string())).collect()
}

/// The last part of each path: the names the copies were kept under.
fn names(paths: &[PathBuf]) -> Vec<String> {
    paths.iter().map(|path| path.file_name().unwrap().to_string_lossy().to_string()).collect()
}

/// Every file under `folder`, at any depth.
fn every(folder: &Path) -> Vec<PathBuf> {
    std::fs::read_dir(folder).into_iter().flatten().flatten().flat_map(|one| match one.path().is_dir() {
        true => every(&one.path()),
        false => vec![one.path()],
    }).collect()
}

/// One test, as the question waiting is the process's one.
#[test]
fn files_chosen_are_copied_in_under_their_own_names_and_answer_the_question_by_their_paths() {
    let folder = std::env::temp_dir().join(format!("gpui_mobile-chosen-{}", std::process::id()));
    let asked = |folder: &Path| {
        let (sender, mut receiver) = oneshot::channel();
        wait(sender, folder.to_path_buf());
        move || receiver.try_recv().expect("the question is still there").expect("an answer was given").expect("no error")
    };

    // One chosen: copied under its own name, inside the app's folder, and that path is the answer.
    let mut said = asked(&folder);
    answer(files(&[(b"first", "IMG_0001.jpg")]));
    let first = said().expect("one was chosen");
    assert_eq!(names(&first), ["IMG_0001.jpg"]);
    assert!(first[0].starts_with(&folder));
    assert_eq!(std::fs::read(&first[0]).unwrap(), b"first");

    // Several at once, of any kind, in the order chosen; the one chosen again keeps its
    // name (each answer has a folder of its own), and the first copy is not written over.
    let mut said = asked(&folder);
    answer(files(&[(b"clip", "VID_0002.mp4"), (b"second", "IMG_0001.jpg"), (b"notes", "plan.pdf")]));
    let several = said().expect("three were chosen");
    assert_eq!(names(&several), ["VID_0002.mp4", "IMG_0001.jpg", "plan.pdf"]);
    assert_eq!(std::fs::read(&several[1]).unwrap(), b"second");
    assert_eq!(std::fs::read(&first[0]).unwrap(), b"first");

    // Two of one name in one answer: the second is numbered.
    let mut said = asked(&folder);
    answer(files(&[(b"a", "dup.png"), (b"b", "dup.png")]));
    assert_eq!(names(&said().expect("two were chosen")), ["dup.png", "dup (2).png"]);

    // Nothing chosen: nothing.
    let mut said = asked(&folder);
    answer(files(&[]));
    assert_eq!(said(), None);

    // A second question before the first is answered: the first hears nothing was chosen.
    let (sender, mut before) = oneshot::channel();
    wait(sender, folder.clone());
    let mut said = asked(&folder);
    assert!(before.try_recv().is_err(), "the question that was put aside is let go");
    answer(files(&[(b"third", "cat.png")]));
    assert_eq!(names(&said().expect("one was chosen")), ["cat.png"]);

    // An answer with no question waiting is let go: nothing is copied.
    answer(files(&[(b"late", "late.png")]));
    assert!(!names(&every(&folder)).contains(&"late.png".to_string()));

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
