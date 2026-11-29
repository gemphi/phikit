//! A file kept on a phone: under its own name, numbered when the name
//! is taken.

use crate::kept::free;

#[test]
fn a_kept_file_takes_its_own_name_and_a_number_when_that_is_taken() {
    let folder = std::env::temp_dir().join(format!("gpui_mobile-kept-{}", std::process::id()));
    std::fs::create_dir_all(&folder).unwrap();
    assert_eq!(free(&folder, "song.mp3"), folder.join("song.mp3"));
    std::fs::write(folder.join("song.mp3"), b"").unwrap();
    assert_eq!(free(&folder, "song.mp3"), folder.join("song (2).mp3"));
    std::fs::write(folder.join("song (2).mp3"), b"").unwrap();
    assert_eq!(free(&folder, "song.mp3"), folder.join("song (3).mp3"));
    // A name with no ending is numbered at its end.
    std::fs::write(folder.join("notes"), b"").unwrap();
    assert_eq!(free(&folder, "notes"), folder.join("notes (2)"));
    let aside = std::env::temp_dir().join(format!("gpui_mobile-kept-done-{}", std::process::id()));
    std::fs::rename(&folder, aside).unwrap();
}
