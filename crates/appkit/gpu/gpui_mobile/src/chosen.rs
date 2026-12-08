//! Files the person chooses, on a phone. A desk asks with a dialog of
//! its disk (gpui's `prompt_for_paths`); a phone has no disk to look
//! through, so the system shows its own picker (Android's picker of
//! documents, `pick.rs`) and says later, from a thread of its own, what
//! was chosen: pictures, videos or any other file, one or several. What
//! it hands over is read once, so each is copied into the app's own
//! folder, every answer into a folder of its own there, under the name
//! it came with: a file chosen again is not renamed, and what is shown
//! and sent of it is its own name (numbered, `kept::free`, only when one
//! answer holds two of one name). Their paths are the answer the dialog
//! would have given: what asked reads files of the disk, as on a desk.
//!
//! One question waits at a time: a second asked before the first is
//! answered takes its place, and the first is told nothing was chosen.

use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};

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

/// The system said: the files chosen, each read from its reader, by its
/// name, in the order chosen; none for nothing chosen. The question
/// waiting is answered with every copy's path; with none waiting (the
/// app started anew while the picker was open) it is let go. A file
/// that cannot be copied makes the answer that error.
pub fn answer<R: Read>(chosen: Vec<(R, String)>) {
    let Some((answer, folder)) = WAITING.lock().ok().and_then(|mut waiting| waiting.take()) else { return };
    let into = batch(&folder);
    let said = match chosen.is_empty() {
        true => Ok(None),
        false => chosen.into_iter().map(|(mut from, name)| bring(&mut from, &into, &name)).collect::<std::io::Result<Vec<_>>>().map(Some),
    };
    _ = answer.send(said.map_err(anyhow::Error::from));
}

/// The folder of one answer's copies: one of its own in `folder`, named
/// by the moment it came (numbered when two come in one moment).
fn batch(folder: &Path) -> PathBuf {
    let moment = SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |since| since.as_millis());
    crate::kept::free(folder, &moment.to_string())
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
