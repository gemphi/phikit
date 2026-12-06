//! A file chosen on a phone: the system's picker hands it over once, it
//! is copied into the app's folder, and the question that waited is
//! answered by the copy's path, as a desk's dialog would answer.

use futures::channel::oneshot;

use crate::chosen::{answer, bring, wait};

/// One test, as the question waiting is the process's one.
#[test]
fn a_picture_chosen_is_copied_in_and_answers_the_question_by_its_path() {
    let folder = std::env::temp_dir().join(format!("gpui_mobile-chosen-{}", std::process::id()));
    let asked = |folder: &std::path::Path| {
        let (sender, mut receiver) = oneshot::channel();
        wait(sender, folder.to_path_buf());
        move || receiver.try_recv().expect("the question is still there").expect("an answer was given").expect("no error")
    };

    // Chosen: copied under its own name, and that path is the answer.
    let mut said = asked(&folder);
    answer(Some((&b"first"[..], "IMG_0001.jpg")));
    let first = folder.join("IMG_0001.jpg");
    assert_eq!(said(), Some(vec![first.clone()]));
    assert_eq!(std::fs::read(&first).unwrap(), b"first");

    // The same name again is numbered; the first copy is not written over.
    let mut said = asked(&folder);
    answer(Some((&b"second"[..], "IMG_0001.jpg")));
    assert_eq!(said(), Some(vec![folder.join("IMG_0001 (2).jpg")]));
    assert_eq!(std::fs::read(&first).unwrap(), b"first");

    // Nothing chosen: nothing, and nothing copied.
    let mut said = asked(&folder);
    answer(None::<(&[u8], &str)>);
    assert_eq!(said(), None);

    // A second question before the first is answered: the first hears nothing was chosen.
    let (sender, mut before) = oneshot::channel();
    wait(sender, folder.clone());
    let mut said = asked(&folder);
    assert!(before.try_recv().is_err(), "the question that was put aside is let go");
    answer(Some((&b"third"[..], "cat.png")));
    assert_eq!(said(), Some(vec![folder.join("cat.png")]));

    // An answer with no question waiting is let go.
    answer(Some((&b"late"[..], "late.png")));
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
