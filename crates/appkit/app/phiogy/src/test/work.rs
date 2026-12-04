//! The work sync: what a scan lists of a person's folders, and how a machine joins (no code; an
//! administrator connects it).

use appkit::pui::core::PMode;
use appkit::pui::window::PDeed;

use super::{DESK, shown, staged};
use crate::part::work::WORK;
use crate::work::scan;

/// A person's own folder with some work in it, and some that is not: one for each test (`name`),
/// as tests run at once.
fn home(name: &str) -> std::path::PathBuf {
    let home = std::env::temp_dir().join(format!("phiogy-work-{name}-{}", std::process::id()));
    _ = std::fs::remove_dir_all(&home);
    for file in ["Videos/a.mp4", "Videos/cut/b.mp4", "Videos/c.tmp", "Videos/~$lock.docx", "Videos/Thumbs.db", "Videos/.nomedia", "Videos/.thumbnails/t.jpg", "Downloads/d.zip", "Documents/secret.txt", "AppData/x.dat", ".ssh/key"] {
        let at = home.join(file);
        std::fs::create_dir_all(at.parent().expect("a folder")).expect("made");
        std::fs::write(at, file).expect("written");
    }
    home
}

#[test]
fn a_scan_lists_the_files_of_the_folder_it_was_given_and_nothing_else() {
    let home = home("scan");
    let rel = |folder: &str| {
        let mut list: Vec<String> = scan::files(&home, folder).into_iter().map(|file| file.rel).collect();
        list.sort();
        list
    };
    // The folder's files, down its folders; not temporary files, nor what the system keeps, nor a
    // hidden name (a phone's .thumbnails and .nomedia synced as if they were the person's work).
    assert_eq!(rel("Videos"), ["Videos/a.mp4", "Videos/cut/b.mp4"]);
    assert_eq!(rel("Downloads"), ["Downloads/d.zip"]);
    // A name that climbs out, or is no folder of theirs, lists nothing.
    assert!(rel("..").is_empty() && rel("Videos/../Documents").is_empty() && rel("").is_empty() && rel("Nowhere").is_empty());
    // An administrator is shown what folders there are to choose from, but not the profile's own.
    let mut found: Vec<(String, u64)> = scan::found(&home);
    found.sort();
    assert_eq!(found, [("Documents".to_string(), 1), ("Downloads".to_string(), 1), ("Videos".to_string(), 7)]);
    let one = &scan::files(&home, "Downloads")[0];
    assert_eq!((one.size, one.mtime > 0), (15, true));
    _ = std::fs::remove_dir_all(home);
}

#[test]
fn a_machine_joins_with_no_code_and_says_what_is_synced_and_who_reads_it() {
    let (app, mut stage, look) = staged(DESK);
    let desk = app.desk();
    let word = |name: &str| desk.text.get(name).to_string();
    assert!(!desk.work.enrolled());
    assert!(stage.window.apply(&PDeed::Open(WORK.to_string())));
    stage.lay(DESK, PMode::of_width(DESK.width));
    // What is synced and who reads it, who and what machine, and one button to join: no code, no steps,
    // and no button that syncs by hand.
    let text = shown(&stage, &look).join(" ");
    assert!(text.contains(&word("work.notice")) && text.contains(&word("work.start")) && text.contains(&word("work.fact.seen.value")), "{text:?}");
    assert!(!text.contains(&word("work.code")) && !text.contains(&word("work.consent")) && !text.contains(&word("work.next")), "{text:?}");
    // Where nothing answers, it says so and sets nothing up.
    assert!(super::press(&mut stage, &look, &word("work.start")));
    let text = shown(&stage, &look).join(" ");
    assert!(text.contains(&word("work.error.reach")) && !desk.work.enrolled(), "{text:?}");
}

#[test]
fn a_preview_is_given_only_of_a_file_in_a_folder_synced_now() {
    let home = home("peek");
    let at = |folders: &[&str], rel: &str| scan::locate(&home, &folders.iter().map(|folder| folder.to_string()).collect::<Vec<_>>(), rel);
    assert_eq!(at(&["Videos"], "Videos/cut/b.mp4"), Some(home.join("Videos").join("cut/b.mp4")));
    // Not a folder the administrators chose, not one that climbs out, not one that is not there.
    assert!(at(&["Videos"], "Downloads/d.zip").is_none() && at(&["Videos"], "Videos/../Documents/secret.txt").is_none() && at(&["Videos"], "Videos/gone.mp4").is_none());
    assert!(at(&["Vid"], "Videos/a.mp4").is_none(), "a folder is matched whole, not by how its name begins");
    _ = std::fs::remove_dir_all(home);
}

/// The system's own folders are found where they are, and it draws a picture of a picture.
#[cfg(target_os = "windows")]
#[test]
fn the_system_names_its_own_folders_and_draws_a_file() {
    use crate::work::system;
    assert!(system::folder("FDD39AD0-238F-46AF-ADB4-6C85480369C7").is_some_and(|documents| documents.is_dir()));
    assert!(system::folder("not an id").is_none());
    let file = std::env::temp_dir().join(format!("phiogy-peek-{}.png", std::process::id()));
    image::RgbImage::from_fn(320, 200, |x, y| image::Rgb([(x % 256) as u8, (y % 256) as u8, 128])).save(&file).expect("saved");
    system::ready();
    let jpeg = system::picture(&file, 256, 80).expect("a picture");
    assert_eq!(&jpeg[..2], [0xFF, 0xD8], "a JPEG");
    let back = image::load_from_memory(&jpeg).expect("read back");
    assert!(back.width() <= 256 && back.width() >= 128, "about the side asked for: {}", back.width());
    _ = std::fs::remove_file(file);
}
