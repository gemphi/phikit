//! A pose as a table of its own, in the form the Blender scripts read
//! one in (`script/character/mark.py`, `data/character/mark.tsv`): the
//! picture, what the pose is of, where the picture was taken from, a
//! mark a joint, in hundredths of the picture across and down, and which
//! joints a person set nearer the eye or farther from it; under them its
//! move, as `data/character/act.tsv` writes one, at rest until
//! `script/character/pose.py` brings it to the marks. Which rows a table
//! has, and what stands in each, is `data/joint.tsv`: a `row` is written
//! anew each time, a `first` only while the table has none that begins
//! so, and every other row the table had stays, so what the script
//! mended is still there when the pose is kept again.

use std::path::{Path, PathBuf};

use appkit::pui::core::PPoint;

use super::pose::Pose;
use super::rig::Rig;
use crate::data;

/// The rows of `data/joint.tsv`, by what each says.
const KEEP: &str = "keep";
const NOTE: &str = "note";
const ROW: &str = "row";
const FIRST: &str = "first";
/// What a row's cells hold places for.
const POSE: &str = "{pose}";
const FILE: &str = "{file}";
const TABLE: &str = "{table}";
const JOINT: &str = "{joint}";
const ACROSS: &str = "{across}";
const DOWN: &str = "{down}";
const VIEW: &str = "{view}";
const DEEP: &str = "{deep}";
/// The end of a table's name, and how a note begins in one.
const END: &str = "tsv";
const HUSH: &str = "# ";

/// A pose's name: its picture's, without its end, in small letters, what
/// is no letter or digit a dash.
pub fn name(file: &str) -> String {
    let stem = Path::new(file).file_stem().map(|stem| stem.to_string_lossy().to_lowercase()).unwrap_or_default();
    let plain: String = stem.chars().map(|one| if one.is_alphanumeric() { one } else { '-' }).collect();
    plain.split('-').filter(|part| !part.is_empty()).collect::<Vec<_>>().join("-")
}

/// Where the tables go: the folder `data/joint.tsv` names, in this
/// crate's own folder where that is on the disk, else under the folder
/// the person's choices are kept in. Nowhere where nothing is kept.
pub fn folder(kept: Option<&str>) -> Option<PathBuf> {
    let row = data::row(data::JOINT);
    let keep = row.iter().find(|cell| cell.first() == Some(&KEEP)).and_then(|cell| cell.get(1))?;
    let (kept, here) = (kept?, Path::new(env!("CARGO_MANIFEST_DIR")));
    match here.is_dir() {
        true => Some(here.join(keep)),
        false => Some(Path::new(kept).join(Path::new(keep).file_name()?)),
    }
}

/// The table of a pose of that name over the picture in that file, as a
/// table of rows tells it (`data/joint.tsv`), after what it was.
pub fn text(told: &str, name: &str, file: &str, rig: &Rig, pose: &Pose, was: &str) -> String {
    let told = data::row(told);
    let of = |word: &'static str| told.iter().filter(move |cell| cell.first() == Some(&word));
    let table = of(KEEP).find_map(|cell| cell.get(2)).map(|prefix| format!("{prefix}/{name}")).unwrap_or_default();
    let view = rig.view.get(pose.now.from).map(|view| view.way.join("\t")).unwrap_or_default();
    let said = |cell: &str| cell.replace(POSE, name).replace(FILE, file).replace(TABLE, &table).replace(VIEW, &view);
    // A joint in a line: its name, where it is, and what its depth is called.
    let line = |cell: &[&str], joint: Option<(&str, PPoint, &str)>| {
        let one = |cell: &&str| {
            let (name, at, deep) = joint.unwrap_or_default();
            said(cell).replace(JOINT, name).replace(ACROSS, &format!("{:.2}", at.x * 100.0)).replace(DOWN, &format!("{:.2}", at.y * 100.0)).replace(DEEP, deep)
        };
        cell.iter().map(one).collect::<Vec<_>>().join("\t")
    };
    let joints = || rig.joint.iter().zip(&pose.now.at).zip(&pose.now.deep).map(|(((name, _), at), deep)| (name.as_str(), *at, rig.depth(*deep).map(|(word, _)| word.as_str())));
    // A row's lines: one a joint set nearer or farther where it names a
    // depth, one a joint where it names a joint, else one.
    let has = |cell: &[&str], word: &str| cell.iter().any(|one| one.contains(word));
    let lines = |cell: &[&str]| match (has(cell, DEEP), has(cell, JOINT)) {
        (true, _) => joints().filter_map(|(name, at, deep)| Some(line(cell, Some((name, at, deep?))))).collect::<Vec<_>>(),
        (false, true) => joints().map(|(name, at, _)| line(cell, Some((name, at, "")))).collect(),
        (false, false) => vec![line(cell, None)],
    };
    let old: Vec<&str> = was.lines().filter(|line| !line.trim().is_empty() && !line.starts_with(HUSH.trim())).collect();
    let begins = |line: &str, word: &str| line.split('\t').next() == Some(word);
    let mut out: Vec<String> = of(NOTE).map(|cell| format!("{HUSH}{}", said(&cell[1..].join("\t")))).collect();
    let mut written: Vec<&str> = Vec::new();
    for cell in told.iter().filter(|cell| matches!(cell.first(), Some(&ROW) | Some(&FIRST)) && cell.len() > 1) {
        let (kind, word, cell) = (cell[0], cell[1], &cell[1..]);
        let stays: Vec<String> = old.iter().filter(|line| kind == FIRST && begins(line, word)).map(|line| line.to_string()).collect();
        out.extend(match stays.is_empty() {
            true => lines(cell),
            false => stays,
        });
        written.push(word);
    }
    out.extend(old.iter().filter(|line| !written.iter().any(|word| begins(line, word))).map(|line| line.to_string()));
    out.join("\n") + "\n"
}

/// Write the table of a pose over the picture in that file into a
/// folder, under the pose's name: where it is now.
pub fn written(folder: &Path, file: &str, rig: &Rig, pose: &Pose) -> std::io::Result<PathBuf> {
    let at = folder.join(name(file)).with_extension(END);
    let was = std::fs::read_to_string(&at).unwrap_or_default();
    let text = text(data::JOINT, &name(file), &file.replace('\\', "/"), rig, pose, &was);
    std::fs::create_dir_all(folder)?;
    std::fs::write(&at, text)?;
    Ok(at)
}
