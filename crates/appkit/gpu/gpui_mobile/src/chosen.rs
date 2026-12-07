//! A file the person chooses, on a phone. A desk asks with a dialog of
//! its disk (gpui's `prompt_for_paths`); a phone has no disk to look
//! through, so the system shows its own picker (Android's photo picker,
//! `pick.rs`) and says later, from a thread of its own, what was chosen.
//! What it hands over is read once, so it is copied into the app's own
//! folder under the name it came with (numbered when that is taken,
//! `kept::free`), and that path is the answer the dialog would have
//! given: what asked reads a file of the disk, as on a desk.
//!
//! One question waits at a time: a second asked before the first is
//! answered takes its place, and the first is told nothing was chosen.

use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use futures::channel::oneshot;

/// Where the answer goes: gpui's `prompt_for_paths` waits on it.
pub type Answer = oneshot::Sender<anyhow::Result<Option<Vec<PathBuf>>>>;

/// The question waiting, and the folder what is chosen is copied into.
static WAITING: Mutex<Option<(Answer, PathBuf)>> = Mutex::new(None);

/// The name a file is copied in under when the system gives none.
const NAMELESS: &str = "chosen";

/// Wait for the system to say what was chosen; it is copied into `folder`.
pub fn wait(answer: Answer, folder: PathBuf) {
    // The question before, if one still waited, is dropped: it hears nothing was chosen.
    _ = WAITING.lock().map(|mut waiting| waiting.replace((answer, folder)));
}

/// The system said: the file chosen, read from `from`, by its name; or
/// nothing chosen. The question waiting is answered; with none waiting
/// (the app started anew while the picker was open) it is let go.
pub fn answer(chosen: Option<(impl Read, &str)>) {
    let Some((answer, folder)) = WAITING.lock().ok().and_then(|mut waiting| waiting.take()) else { return };
    let said = chosen.map(|(mut from, name)| bring(&mut from, &folder, name)).transpose();
    _ = answer.send(said.map(|path| path.map(|path| vec![path])).map_err(anyhow::Error::from));
}

/// Copy what `from` reads into `folder`, under `name` or the next free
/// one, and say where it went. Only the name's last part is taken: a
/// name with folders in it never writes outside `folder`.
pub fn bring(from: &mut impl Read, folder: &Path, name: &str) -> std::io::Result<PathBuf> {
    std::fs::create_dir_all(folder)?;
    let name = Path::new(name).file_name().map_or_else(|| NAMELESS.to_string(), |name| name.to_string_lossy().to_string());
    let to = crate::kept::free(folder, &name);
    std::io::copy(from, &mut std::fs::File::create(&to)?)?;
    Ok(to)
}
