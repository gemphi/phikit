//! Pictures, videos and files people share in a room, as the web's room
//! shares them (puikit's `media.ts`; Phiora's `media.mjs`): a file goes
//! to the room first, under the person's session, saying how far it has
//! gone, and a message then carries it by the id the room gave it. What
//! the room's people shared is read through Phiora under the same
//! session, so only they reach it, and kept in the person's folder by its
//! id (which names its bytes), so each is read once. All of it off the
//! window's thread: the window asks, and is told when it is there.
//!
//! Everything sent and read, and every word, is `data/share.tsv`. A
//! guest shares nothing (Phiora would refuse them); where Phiora does not
//! answer, nothing is sent.

use std::collections::HashSet;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{Sender, channel};
use std::sync::{Arc, Mutex};

use appkit::service::{PRoom, PTable};
use serde_json::Value;

use super::Kept;
use crate::data;
use crate::phiora::{Phiora, Verb};
use crate::site::Carried;

/// What to do with a file once it is read: nothing (a picture, drawn
/// where it was posted), open it in the system's own program, or keep a
/// copy where the person says.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Then {
    Show,
    Open,
    Keep,
}

/// One file to read: the room, its id there, its name, and what then.
type Want = (String, String, String, Then);

/// What is shared in a room, as this window has it.
#[derive(Debug, Default)]
pub struct Media {
    /// The files on their way to a room: each one's name and how far it
    /// has gone; and why any that was not sent was not.
    going: Arc<Mutex<Vec<(String, f32)>>>,
    refused: Arc<Mutex<Vec<String>>>,
    /// The files read that the person asked to open or keep, for the
    /// window to hand to the system; and how many were read, so what
    /// shows them is drawn again.
    ready: Arc<Mutex<Vec<(PathBuf, Then)>>>,
    got: Arc<AtomicU64>,
    /// What carries a file to read to the thread that reads them, and
    /// the files asked for already.
    read: Mutex<Option<Sender<Want>>>,
    asked: Mutex<HashSet<String>>,
    /// The person's own files across their rooms (`mine.rs`).
    pub(super) mine: super::fetch::Once,
}

/// The kind a file is by its ending, and the type it is sent as.
fn kind_of(path: &Path) -> Option<(String, String)> {
    let ending = path.extension()?.to_string_lossy().to_lowercase();
    data::row(data::SHARE).into_iter().find(|cell| cell.len() == 3 && cell[0] == ending).map(|cell| (cell[1].to_string(), cell[2].to_string()))
}

/// A name that is safe as one step of a path on every system.
fn safe(name: &str) -> String {
    let safe: String = name.chars().map(|c| match c.is_alphanumeric() || "-_.() ".contains(c) {
        true => c,
        false => '-',
    }).collect();
    Some(safe.trim().trim_start_matches('.').to_string()).filter(|safe| !safe.is_empty()).unwrap_or_else(|| "-".to_string())
}

/// The pictures among what a message carries that were read, by the keys
/// they are drawn by: they stand where the pictures posted with it do.
pub fn pictures(list: &[Carried]) -> Vec<String> {
    let word = PTable::read(data::SHARE);
    list.iter().filter(|one| one.kind == word.get("kind.picture") && !one.shown.is_empty()).map(|one| one.shown.clone()).collect()
}

/// Whether a file a message carries is a video, or a file of another
/// kind: what it stands as besides the pictures, where it is one.
pub fn film(one: &Carried) -> Option<bool> {
    let word = PTable::read(data::SHARE);
    match one.kind.as_str() {
        kind if kind == word.get("kind.picture") => None,
        kind => Some(kind == word.get("kind.video")),
    }
}

/// Where a file shared in a room is kept under a folder: a folder a room,
/// in that a folder a file by its id, the file under its own name.
fn place(shelf: &Path, room: &str, id: &str, name: &str) -> PathBuf {
    shelf.join(safe(room)).join(safe(id)).join(safe(name))
}

/// Read a file Phiora keeps, wherever it says it is (the media store,
/// through a link that runs out soon): its bytes, or nothing.
fn fetch(phiora: &Phiora, path: &str, word: &PTable) -> Option<Vec<u8>> {
    let (status, said, body) = phiora.ask_bytes(Verb::Fetch, path, "", &[], &mut |_| ())?;
    if status == word.get("moved") {
        let place = said.iter().filter_map(|line| line.split_once(':')).find(|(name, _)| name.trim().eq_ignore_ascii_case(word.get("location")))?.1.trim();
        let (origin, rest) = place.split_once("://").map(|(scheme, rest)| (scheme, rest.split_once('/').unwrap_or((rest, ""))))?;
        let elsewhere = Phiora::at(&format!("{origin}://{}", rest.0));
        let (status, _, body) = elsewhere.ask_bytes(Verb::Fetch, &format!("/{}", rest.1), "", &[], &mut |_| ())?;
        return (status == PTable::read(data::PHIORA).get("fine")).then_some(body);
    }
    (status == PTable::read(data::PHIORA).get("fine")).then_some(body)
}

impl Kept {
    /// The folder shared files are kept in.
    fn shelf(&self) -> PathBuf {
        let word = PTable::read(data::SHARE);
        self.store.as_ref().map_or_else(|| std::env::temp_dir().join(word.get("passing")), |store| PathBuf::from(store.path()).join(word.get("folder")))
    }

    /// Where a file shared in a room is on this disk, once it was read.
    pub fn local(&self, room: &str, id: &str, name: &str) -> PathBuf {
        place(&self.shelf(), room, id, name)
    }

    /// A file shared in a room, from this disk where it was read, else
    /// asked for (once) and nothing yet: the window is drawn again when
    /// it is there.
    pub fn shared(&self, room: &str, id: &str, name: &str) -> Option<PathBuf> {
        let at = self.local(room, id, name);
        match at.is_file() {
            true => Some(at),
            false => {
                self.want((room.to_string(), id.to_string(), name.to_string(), Then::Show));
                None
            }
        }
    }

    /// Open a file shared in a room in the system's own program, or keep
    /// a copy where the person says: at once where it was read, else once
    /// it is.
    pub fn take(&self, room: &str, id: &str, name: &str, then: Then) {
        let at = self.local(room, id, name);
        match at.is_file() {
            true => self.media.ready.lock().into_iter().for_each(|mut ready| ready.push((at.clone(), then))),
            false => {
                // Asked again, whatever was asked before: this time something is done with it.
                if let Ok(mut asked) = self.media.asked.lock() {
                    asked.remove(&at.to_string_lossy().to_string());
                }
                self.want((room.to_string(), id.to_string(), name.to_string(), then));
            }
        }
    }

    /// The files read that the person asked to open or keep, each once.
    pub fn ready(&self) -> Vec<(PathBuf, Then)> {
        self.media.ready.lock().map(|mut ready| std::mem::take(&mut *ready)).unwrap_or_default()
    }

    /// How many shared files were read: what shows them is drawn again
    /// when it turns.
    pub fn got(&self) -> u64 {
        self.media.got.load(Ordering::Relaxed)
    }

    /// Ask the reading thread for a file, once; the thread begins with
    /// the first.
    fn want(&self, want: Want) {
        let key = self.local(&want.0, &want.1, &want.2).to_string_lossy().to_string();
        let new = self.media.asked.lock().is_ok_and(|mut asked| asked.insert(key));
        let Some(phiora) = self.phiora.borrow().clone().filter(|_| new) else { return };
        let Ok(mut read) = self.media.read.lock() else { return };
        if read.is_none() {
            let (send, wanted) = channel::<Want>();
            let (ready, got, shelf) = (Arc::clone(&self.media.ready), Arc::clone(&self.media.got), self.shelf());
            let thread = std::thread::Builder::new().spawn(move || {
                let word = PTable::read(data::SHARE);
                wanted.iter().for_each(|(room, id, name, then)| {
                    let path = PRoom::default().file(&room, &id, then == Then::Keep);
                    let Some(body) = fetch(&phiora, &path, &word) else { return };
                    let at = place(&shelf, &room, &id, &name);
                    let kept = at.parent().is_some_and(|folder| std::fs::create_dir_all(folder).is_ok()) && std::fs::write(&at, body).is_ok();
                    if kept {
                        got.fetch_add(1, Ordering::Relaxed);
                        if then != Then::Show {
                            ready.lock().into_iter().for_each(|mut ready| ready.push((at.clone(), then)));
                        }
                    }
                });
            });
            *read = thread.ok().map(|_| send);
        }
        read.iter().for_each(|read| _ = read.send(want.clone()));
    }

    /// What a message read from the room carries (its row's `media`),
    /// each picture, and each video's poster, with the key it is drawn
    /// by once it was read (`posted`, the site's word for a picture of
    /// this disk); the rest is read when the person asks for it.
    pub fn carried(&self, room: &str, list: &Value, posted: &str) -> Vec<Carried> {
        let word = PTable::read(data::SHARE);
        let text = |one: &Value, name: &str| one[word.get(name)].as_str().unwrap_or_default().to_string();
        let shown = |id: &str, name: &str| self.shared(room, id, name).map(|at| format!("{posted}{}", at.to_string_lossy().replace('\\', "/").trim_start_matches('/'))).unwrap_or_default();
        list.as_array().into_iter().flatten().map(|one| {
            let (id, kind, name, poster) = (text(one, "answer.id"), text(one, "answer.kind"), text(one, "answer.name"), text(one, "answer.poster"));
            let shown = match kind.as_str() {
                kind if kind == word.get("kind.picture") => shown(&id, &name),
                kind if kind == word.get("kind.video") && !poster.is_empty() => shown(&poster, &poster),
                _ => String::new(),
            };
            Carried { size: one[word.get("answer.size")].as_u64().unwrap_or_default(), id, kind, name, poster, shown }
        }).collect()
    }

    /// Say why a file was not sent.
    pub fn refuse(&self, why: String) {
        self.media.refused.lock().into_iter().for_each(|mut refused| refused.push(why.clone()));
    }

    /// The files on their way to the room, and how far each has gone.
    pub fn going(&self) -> Vec<(String, f32)> {
        self.media.going.lock().map(|going| going.clone()).unwrap_or_default()
    }

    /// Why the files last chosen that were not sent were not.
    pub fn refused(&self) -> Vec<String> {
        self.media.refused.lock().map(|refused| refused.clone()).unwrap_or_default()
    }

    /// Share a file of this disk in a room (its name on the line), in a
    /// message of its own (`id`), answering one where `reply` names it:
    /// sent to the room on a thread of its own, saying how far it has
    /// gone, then carried. `Err` is why it cannot be sent at all.
    pub fn share(&self, room: &str, path: &Path, id: &str, reply: &str) -> Result<(), String> {
        let word = PTable::read(data::SHARE);
        let name = path.file_name().map(|name| name.to_string_lossy().to_string()).unwrap_or_default();
        let say = |what: &str| word.get(what).replace("{name}", &name);
        let phiora = self.phiora.borrow().clone().ok_or_else(|| say("say.nowhere"))?;
        if self.guest() {
            return Err(say("say.guest"));
        }
        let (_, kind) = kind_of(path).ok_or_else(|| say("say.kind"))?;
        let unsent = say("say.nowhere");
        if let Ok(mut refused) = self.media.refused.lock() {
            refused.clear();
        }
        let (going, refused, again, got) = (Arc::clone(&self.media.going), Arc::clone(&self.media.refused), Arc::clone(&self.again), Arc::clone(&self.media.got));
        let (room, path, id, reply) = (room.to_string(), path.to_path_buf(), id.to_string(), reply.to_string());
        going.lock().into_iter().for_each(|mut going| going.push((name.clone(), 0.0)));
        let sent = std::thread::Builder::new().spawn(move || {
            // Each hundredth it goes, the window is drawn again.
            let part = |done: f32| going.lock().into_iter().for_each(|mut going| {
                going.iter_mut().filter(|(one, _)| *one == name).filter(|(_, at)| (*at * 100.0) as u32 != (done * 100.0) as u32).for_each(|(_, at)| {
                    *at = done;
                    got.fetch_add(1, Ordering::Relaxed);
                })
            });
            let said = |what: &str| word.get(what).replace("{name}", &name);
            let why = match std::fs::read(&path) {
                Err(_) => Some(said("say.unread")),
                Ok(body) => {
                    let shared = PRoom::default();
                    let answer = phiora.ask_bytes(Verb::Send, &shared.send(&room, &name), &kind, &body, &mut |done| part(done));
                    match answer {
                        Some((status, _, said)) if status == word.get("taken") => {
                            let media: Value = serde_json::from_slice::<Value>(&said).unwrap_or_default()[word.get("answer.media")].clone();
                            let (path, body) = shared.carry(&room, &id, "", &[media[word.get("answer.id")].as_str().unwrap_or_default().to_string()], &reply);
                            // The message is carried whatever Phiora says of it: the room is heard again either way.
                            _ = phiora.said(&path, &body);
                            again.store(true, Ordering::Relaxed);
                            None
                        }
                        // A room whose server has no way to take files yet is
                        // said so, in plain words.
                        Some((status, ..)) if status == word.get("missing") => Some(word.get("say.notyet").replace("{name}", &name)),
                        Some((_, _, said)) => {
                            let why = serde_json::from_slice::<Value>(&said).ok().and_then(|said| said[word.get("answer.message")].as_str().map(str::to_string));
                            Some(word.get("say.unsent").replace("{name}", &name).replace("{why}", &why.unwrap_or_else(|| word.get("say.why").to_string())))
                        }
                        None => Some(said("say.nowhere")),
                    }
                }
            };
            going.lock().into_iter().for_each(|mut going| going.retain(|(one, _)| *one != name));
            why.into_iter().for_each(|why| refused.lock().into_iter().for_each(|mut refused| refused.push(why.clone())));
            got.fetch_add(1, Ordering::Relaxed);
        });
        sent.map(|_| ()).map_err(|_| unsent)
    }
}
