//! The sync itself: a thread that beats to the server, and when the administrators say recording is on,
//! lists the folders they chose, asks which files the server lacks, and sends those. It does not
//! stop when a file cannot be read; it says so in what it reports. It ends when the window does,
//! or when the server no longer knows the machine.

use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use appkit::service::PTable;
use serde_json::{Value, json};

use super::peek::Peeks;
use super::scan::{self, Entry};
use super::wire::{Body, Server};
use super::{Status, consent};
use crate::data;
use crate::phiora::{Phiora, Verb};

/// Put what is so now into what the window reads, whatever thread says it.
fn say(status: &Mutex<Status>, change: impl FnOnce(&mut Status)) {
    if let Ok(mut status) = status.lock() {
        change(&mut status);
    }
}

/// What this machine is called to the server.
/// What this machine is called, as the server and the drawer show it: the system's setting at a
/// desk, the phone's own name on a phone.
pub(crate) fn host() -> String {
    ["COMPUTERNAME", "HOSTNAME"].iter().find_map(|name| std::env::var(name).ok()).or_else(appkit::screen::phone::name).unwrap_or_default()
}

/// Send the files of the folders the server named that it lacks; how many were left unsent.
fn send(server: &Server, home: &Path, folders: &[String], status: &Mutex<Status>, word: &PTable) -> usize {
    let batch = word.get("batch").parse::<usize>().unwrap_or(1).max(1);
    let all: Vec<Entry> = folders.iter().flat_map(|folder| scan::files(home, folder)).collect();
    let mut left = 0;
    for chunk in all.chunks(batch) {
        let list: Vec<Value> = chunk.iter().map(|one| json!({ "path": one.rel, "size": one.size, "mtime": one.mtime, "created": one.created })).collect();
        let Ok((code, answer)) = server.json("POST", "/machine/index", json!({ "files": list })) else { return left + chunk.len() };
        let want: Vec<&str> = answer["want"].as_array().into_iter().flatten().filter_map(Value::as_str).collect();
        if code != word.get("fine") {
            return left + chunk.len();
        }
        left += want.len();
        say(status, |status| status.pending = left);
        for one in chunk.iter().filter(|one| want.contains(&one.rel.as_str())) {
            let path = format!("/machine/file?path={}&mtime={}", crate::make::enc(&one.rel), one.mtime);
            match server.call("PUT", &path, Body::File(&one.abs, one.size)) {
                Ok((code, _)) if code == word.get("fine") => {
                    left -= 1;
                    say(status, |status| (status.pending, status.sent) = (left, status.sent + 1));
                }
                Ok((_, why)) | Err(why) => say(status, |status| status.error = why.chars().take(120).collect()),
            }
        }
    }
    left
}

/// Beat, hand on what the administrators asked to see, and where recording is on and it is time (or
/// an administrator asked), sync. How many seconds until the next beat: sooner while an
/// administrator is watching. Ends with `Err` when the server has no such machine now.
fn round(server: &Server, home: &Path, status: &Arc<Mutex<Status>>, scanned: &mut Option<Instant>, word: &PTable, peeks: &Peeks, synced: &Mutex<Vec<String>>, walking: &Arc<AtomicBool>) -> Result<u64, String> {
    let (pending, error) = status.lock().map(|status| (status.pending, status.error.clone())).unwrap_or_default();
    let found: Vec<Value> = scan::found(home).into_iter().map(|(path, files)| json!({ "path": path, "files": files })).collect();
    let (code, beat) = server.json("POST", "/machine/beat", json!({ "host": host(), "found": found, "status": { "pending": pending, "error": error } }))?;
    if code == word.get("refused") {
        return Err(word.get("error.refused").to_string());
    }
    let (recording, asked) = (beat["recording"].as_bool().unwrap_or(false), beat["sync"].as_bool().unwrap_or(false));
    let folders: Vec<String> = beat["folders"].as_array().into_iter().flatten().filter_map(|folder| folder["path"].as_str()).map(str::to_string).collect();
    say(status, |status| (status.recording, status.folders, status.seen) = (recording, folders.clone(), Some(Instant::now())));
    _ = synced.lock().map(|mut synced| synced.clone_from(&folders));
    if recording {
        peeks.ask(&beat["peek"]);
        peeks.pull(&beat["pull"]);
    }
    let next = beat["soon"].as_u64().unwrap_or_else(|| word.get("beat").parse().unwrap_or(30));
    let due = scanned.is_none_or(|at| at.elapsed() >= Duration::from_secs(word.get("scan").parse().unwrap_or(0)));
    // The scan walks every file of the folders, which takes minutes on a full Downloads: it runs on a thread
    // of its own, one at a time, so the beats, previews and pulls go on meanwhile.
    if recording && (due || asked) && !walking.swap(true, Ordering::AcqRel) {
        *scanned = Some(Instant::now());
        let (at, key) = peeks.with.lock().map(|with| with.clone()).unwrap_or_default();
        let (status, done, home) = (Arc::clone(status), Arc::clone(walking), home.to_path_buf());
        let walk = std::thread::Builder::new().spawn(move || {
            say(&status, |status| status.error.clear());
            let left = send(&Server::new(&at, &key), &home, &folders, &status, &PTable::read(data::WORK));
            say(&status, |status| (status.pending, status.synced) = (left, (left == 0).then(Instant::now).or(status.synced)));
            done.store(false, Ordering::Release);
        });
        if walk.is_err() {
            walking.store(false, Ordering::Release);
        }
    }
    Ok(next)
}

/// Join again by the person's session, where the server no longer knows the key: the new id and
/// key, or why not.
fn rejoin(phiora: &Phiora, notice: &str, word: &PTable) -> Result<(String, String), String> {
    let (done, said) = phiora.record(Verb::Post, "/machine/consent", &consent("", notice).to_string()).ok_or_else(|| word.get("error.reach").to_string())?;
    let answer: Value = serde_json::from_str(&said).unwrap_or_default();
    let (id, key) = (answer["id"].as_str().unwrap_or_default(), answer["key"].as_str().unwrap_or_default());
    match done && !key.is_empty() {
        true => Ok((id.to_string(), key.to_string())),
        false => Err(answer["message"].as_str().unwrap_or(word.get("error.rejoin")).to_string()),
    }
}

/// How a machine joins again where the server no longer knows its key: by the person's session, with
/// what they were told; and what it rings once it has, so the window keeps the new key.
pub struct Again {
    pub phiora: Phiora,
    pub notice: String,
    pub ring: Arc<std::sync::atomic::AtomicU64>,
}

/// Start the thread: it lives as long as the window holds the status. Where the server no longer knows
/// the key (it never had it, or lost it), the machine joins again once (`again`), and waits, as a new
/// one does, for an administrator to connect it.
pub fn spawn(at: String, key: String, status: Arc<Mutex<Status>>, mut again: Option<Again>) {
    let thread = std::thread::Builder::new().spawn(move || {
        let (mut server, word, home) = (Server::new(&at, &key), PTable::read(data::WORK), scan::home());
        let mut scanned = None;
        let walking = Arc::new(AtomicBool::new(false));
        let synced = Arc::new(Mutex::new(Vec::new()));
        let peeks = Peeks::spawn(&at, &key, home.clone().unwrap_or_default(), Arc::clone(&synced));
        let mut next: u64;
        while Arc::strong_count(&status) > 1 {
            // A machine with no key was never joined: nothing to beat with, so it goes straight to
            // joining by the person's session (the server answers a keyless beat 403, not 401).
            let done = match (server.named(), &home) {
                (false, _) => Err(word.get("error.refused").to_string()),
                (true, Some(home)) => round(&server, home, &status, &mut scanned, &word, &peeks, &synced, &walking),
                (true, None) => Err(word.get("error.home").to_string()),
            };
            match (done, again.take()) {
                (Ok(soon), kept) => (again, next) = (kept, soon),
                (Err(why), Some(again)) if why == word.get("error.refused") => match rejoin(&again.phiora, &again.notice, &word) {
                    Ok((id, key)) => {
                        server = Server::new(&at, &key);
                        _ = peeks.with.lock().map(|mut with| with.1.clone_from(&key));
                        say(&status, |status| (status.joined, status.error) = (Some((id, key)), String::new()));
                        again.ring.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        continue;
                    }
                    Err(why) => return say(&status, |status| (status.revoked, status.error) = (true, why)),
                },
                (Err(why), _) if why == word.get("error.refused") || why == word.get("error.home") => return say(&status, |status| (status.revoked, status.error) = (true, why)),
                (Err(why), kept) => {
                    (again, next) = (kept, word.get("beat").parse().unwrap_or(30));
                    say(&status, |status| status.error = why);
                }
            }
            std::thread::sleep(Duration::from_secs(next));
        }
    });
    _ = thread;
}
