//! The house looks every appkit app wears, on the desk and the phone
//! alike: `asset/look.tsv`, built into the program with the other shared
//! assets. They are the web's, brought over as the browser works them
//! out (`script/web-look.mjs`), and appkit owns them: an app names the
//! ones it wears and never keeps a copy of their rows.

use super::PBundle;
use crate::pui::core::PAsset;

/// The house looks' table.
pub const LOOK: &str = "look.tsv";

/// The rows of the house looks of those names (between spaces), as an
/// app's look table writes them (`look kind token value`).
pub fn looks(names: &str) -> String {
    let wanted: Vec<&str> = names.split_whitespace().collect();
    let table = PBundle.load(LOOK).map(|bytes| String::from_utf8_lossy(&bytes).into_owned()).unwrap_or_default();
    table.lines().filter(|line| line.split('\t').next().is_some_and(|name| wanted.contains(&name))).map(|line| format!("{line}\n")).collect()
}
