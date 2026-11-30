//! Previews for the administrators: a file of a synced folder shown on their page before it is
//! synced. The server names what it wants on a beat (`peek` in its answer): the picture Explorer
//! draws of a file (`thumb`), or the file itself (`file`), to play or read. Two threads of their
//! own send them, pictures and files apart, so a picture is not kept waiting behind a video going
//! up, and the beats go on meanwhile. What is not in a folder synced now is never sent. A file the
//! administrators pulled (`pull` in the answer) goes up whole on the files' thread, at once, to be
//! kept as a version: it does not wait for a scan to pass it.

use std::collections::HashSet;
use std::path::PathBuf;
use std::sync::mpsc::{Sender, channel};
use std::sync::{Arc, Mutex};

use appkit::service::PTable;
use serde_json::Value;

use super::scan;
use super::system;
use super::wire::{Body, Server};
use crate::data;

/// One thing asked for: the file as the server knows it, and whether its picture or itself.
struct Ask {
    path: String,
    kind: String,
}

/// The two senders, and the server and key they send with (the key changes when the machine joins again).
pub struct Peeks {
    thumb: Sender<Ask>,
    file: Sender<Ask>,
    busy: Arc<Mutex<HashSet<String>>>,
    pub with: Arc<Mutex<(String, String)>>,
}

impl Peeks {
    pub fn spawn(at: &str, key: &str, home: PathBuf, folders: Arc<Mutex<Vec<String>>>) -> Peeks {
        let (busy, with) = (Arc::new(Mutex::new(HashSet::new())), Arc::new(Mutex::new((at.to_string(), key.to_string()))));
        let sender = |pictures: bool| {
            let (tx, rx) = channel::<Ask>();
            let (busy, with, home, folders) = (Arc::clone(&busy), Arc::clone(&with), home.clone(), Arc::clone(&folders));
            _ = std::thread::Builder::new().spawn(move || {
                if pictures {
                    system::ready();
                }
                for ask in rx {
                    let synced = folders.lock().map(|folders| folders.clone()).unwrap_or_default();
                    send(&ask, &home, &synced, &with);
                    _ = busy.lock().map(|mut busy| busy.remove(&format!("{}\n{}", ask.kind, ask.path)));
                }
            });
            tx
        };
        Peeks { thumb: sender(true), file: sender(false), busy, with }
    }

    /// What the server asked for on a beat: each one not already on its way is sent.
    pub fn ask(&self, list: &Value) {
        for one in list.as_array().into_iter().flatten() {
            let (Some(path), Some(kind)) = (one["path"].as_str(), one["kind"].as_str()) else { continue };
            let fresh = self.busy.lock().is_ok_and(|mut busy| busy.insert(format!("{kind}\n{path}")));
            let to = match kind {
                "thumb" => &self.thumb,
                _ => &self.file,
            };
            if fresh {
                _ = to.send(Ask { path: path.to_string(), kind: kind.to_string() });
            }
        }
    }

    /// The files the administrators pulled, named on a beat: each goes up whole on the files' thread.
    pub fn pull(&self, list: &Value) {
        let asks = list.as_array().into_iter().flatten().filter_map(Value::as_str).map(|path| serde_json::json!({ "path": path, "kind": "pull" }));
        self.ask(&Value::Array(asks.collect()));
    }
}

/// Send one: the picture, or the file itself where it is no larger than a file may be; an empty one
/// says this machine has none to give (no picture, too large, or not in a folder synced now).
fn send(ask: &Ask, home: &std::path::Path, folders: &[String], with: &Mutex<(String, String)>) {
    let word = PTable::read(data::WORK);
    let (at, key) = with.lock().map(|with| with.clone()).unwrap_or_default();
    let server = Server::new(&at, &key);
    let found = scan::locate(home, folders, &ask.path).and_then(|abs| Some((std::fs::metadata(&abs).ok()?, abs)));
    let (mtime, size) = found.as_ref().map_or((0, 0), |(meta, _)| (scan::stamps(meta).0, meta.len()));
    let largest = word.get("largest").parse::<u64>().unwrap_or(0);
    let side = word.get("thumb.side").parse::<i32>().unwrap_or(256);
    let quality = word.get("thumb.quality").parse::<u8>().unwrap_or(80);
    let path = format!("/machine/peek?path={}&kind={}&mtime={mtime}&size={size}", crate::make::enc(&ask.path), crate::make::enc(&ask.kind));
    _ = match (found, ask.kind.as_str()) {
        (Some((_, abs)), "thumb") => match system::picture(&abs, side, quality) {
            Some(jpeg) => server.call("PUT", &path, Body::Bytes(&jpeg)),
            None => server.call("PUT", &path, Body::Bytes(&[])),
        },
        (Some((meta, abs)), "file") if meta.len() <= largest => server.call("PUT", &path, Body::File(&abs, meta.len())),
        // A pull is the file kept on the server; one this machine cannot give stays asked for, and is tried again.
        (Some((meta, abs)), "pull") if meta.len() <= largest => server.call("PUT", &format!("/machine/file?path={}&mtime={mtime}", crate::make::enc(&ask.path)), Body::File(&abs, meta.len())),
        (_, "pull") => Ok(Default::default()),
        _ => server.call("PUT", &path, Body::Bytes(&[])),
    };
}
