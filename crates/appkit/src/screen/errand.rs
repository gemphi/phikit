//! Errands: what a part asked for that only the system can do. A part
//! wishes for one as it wishes for any deed; the stage, which cannot do
//! it, keeps it, and the screen does it here after the event that asked.
//!
//! * `Copy` puts a text where the system keeps what was copied.
//! * `Paste` types what the system keeps as copied into the field that
//!   has the keys, on one line, as the paste chord does.
//! * `Launch` opens a file in the system's own program for it.
//! * `Save` asks the person where a copy of a file is to be kept, in
//!   the system's own dialog, which opens in their own folder with the
//!   file's name; a copy is kept where they say, and none when they
//!   close the dialog. A system that hides a file's ending in its
//!   dialog gives back a name without one: the copy is then given the
//!   file's own ending, unless something stands there under that name.
//! * `Choose` asks the person for files, in the system's own dialog,
//!   which takes as many as they pick, and tells the app its word with
//!   a file's path after it, once for each file, in the order given.
//! * `Snap` asks the person for a picture taken now with the system's
//!   camera (a phone's, `phone::snap`), and tells the app its word with
//!   the picture's path after it. A system with no camera to open asks
//!   for a file instead, as `Choose` does: the app hears the same word.
//! * `Share` hands a text to the system's own way of sharing: a phone's
//!   sheet (`phone::share`); a desk, which has none, copies it instead.

use std::path::{Path, PathBuf};

use futures::channel::oneshot;
use gpui::{ClipboardItem, Context, PathPromptOptions};

use super::{PScreen, warn};
use crate::pui::window::PDeed;

/// Where a copy is kept: where the person said, with the file's own
/// ending when they gave none and nothing has that name already.
pub fn place(from: &Path, to: PathBuf) -> PathBuf {
    match (to.extension(), from.extension()) {
        (None, Some(ending)) => Some(to.with_extension(ending)).filter(|with| !with.exists()).unwrap_or(to),
        _ => to,
    }
}

/// What the app is told of the files a person chose: its word with a
/// file's path after it, once for each file.
pub fn chosen(word: &str, path: &[PathBuf]) -> Vec<String> {
    path.iter().map(|path| format!("{word} {}", path.display())).collect()
}

/// Do one errand. A deed that is none is not the screen's, and is left.
pub fn run(deed: PDeed, cx: &mut Context<PScreen>) {
    match deed {
        PDeed::Copy(text) => cx.write_to_clipboard(ClipboardItem::new_string(text)),
        // A desk shares by copying.
        PDeed::Share(text) => {
            if !super::phone::share(&text) {
                cx.write_to_clipboard(ClipboardItem::new_string(text));
            }
        }
        PDeed::Paste => {
            let typed = super::key::line(&cx.read_from_clipboard().and_then(|item| item.text()).unwrap_or_default());
            let pasted = cx.spawn(async move |screen, cx| {
                // An app gone meanwhile (a phone closed its window) is left alone.
                _ = cx.alive().then(|| {
                    screen.update(cx, |screen, cx| {
                        typed.into_iter().for_each(|key| _ = screen.stage.send(&crate::pui::core::PEvent::KeyDown(key)));
                        cx.notify();
                    })
                });
            });
            pasted.detach();
        }
        PDeed::Launch(path) => cx.open_with_system(Path::new(&path)),
        PDeed::Save(path) => {
            let from = PathBuf::from(path);
            let name = from.file_name().map(|name| name.to_string_lossy().to_string());
            let folder = std::env::home_dir().unwrap_or_default();
            let asked = cx.prompt_for_new_path(&folder, name.as_deref());
            let kept = async move {
                // A dialog that was closed, or could not open, keeps nothing.
                let Ok(Ok(Some(to))) = asked.await else { return };
                let to = place(&from, to);
                match std::fs::copy(&from, &to) {
                    // A phone's own apps are told of it (`phone::kept`).
                    Ok(_) => super::phone::kept(&to),
                    Err(error) => warn(&format!("a copy could not be kept at {}: {error}", to.display())),
                }
            };
            cx.background_executor().spawn(kept).detach();
        }
        PDeed::Choose(word) => ask(cx, word, None),
        // The camera where the system has one to open; else the dialog.
        PDeed::Snap(word) => ask(cx, word, super::phone::snap()),
        _ => {}
    }
}

/// What the system answers to a question asked of it: the files it was
/// given (`asked`), or the system's dialog for files where none was.
type Asked = oneshot::Receiver<gpui::Result<Option<Vec<PathBuf>>>>;

/// Ask the person for files, and tell the app the word with each file's
/// path after it, in the order given.
fn ask(cx: &mut Context<PScreen>, word: String, asked: Option<Asked>) {
    let asked = asked.unwrap_or_else(|| cx.prompt_for_paths(PathPromptOptions { files: true, directories: false, multiple: true, prompt: None }));
    let told = cx.spawn(async move |screen, cx| {
        // A dialog that was closed tells nothing.
        let Ok(Ok(Some(path))) = asked.await else { return };
        let word = chosen(&word, &path);
        _ = cx.alive().then(|| {
            screen.update(cx, |screen, cx| {
                word.iter().for_each(|word| _ = screen.stage.tell(word));
                cx.notify();
            })
        });
    });
    told.detach();
}
