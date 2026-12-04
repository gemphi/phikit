//! The files of the folders a machine syncs, as a scan lists them: where each is, how big, when it
//! changed. A link is not followed and a file the table skips is not listed, so a scan stays inside
//! the folder it was given. Every file is listed, however large: the administrators see it, and the
//! bound on what is sent is the sync's (`largest`).

use std::path::{Path, PathBuf};
use std::time::UNIX_EPOCH;

use appkit::service::PTable;

use super::system;
use crate::data;

/// A file to sync: its path as the server knows it (`Videos/cut.mp4`), where it is, its size in
/// bytes and the time it changed in milliseconds.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Entry {
    pub rel: String,
    pub abs: PathBuf,
    pub size: u64,
    pub mtime: i64,
    /// When it was made, as the system keeps it (milliseconds), so an administrator can pick by date.
    pub created: i64,
}

/// The person's own folder: on a phone the shared storage, whose folders are the person's own
/// (`DCIM`, `Download`; read once they let the app, `part/work.rs`); at a desk, where the first of
/// the settings the table names points.
pub fn home() -> Option<PathBuf> {
    let desk = || data::row(data::WORK).into_iter().filter(|cell| cell.first() == Some(&"home")).filter_map(|cell| std::env::var(cell.get(1)?).ok()).map(PathBuf::from).find(|path| path.is_dir());
    appkit::screen::phone::storage().or_else(desk)
}

/// The system's own folders the table names (`known`), by the name the server knows them by, where
/// they are on this machine: theirs only while it is the person's own folder that is looked in (a
/// folder made to try a scan has none).
fn known(home: &Path) -> Vec<(String, PathBuf)> {
    let rows = data::row(data::WORK);
    match self::home().is_some_and(|own| own == home) {
        true => rows.iter().filter(|cell| cell.first() == Some(&"known")).filter_map(|cell| Some((cell.get(1)?.to_string(), system::folder(cell.get(2)?)?))).collect(),
        false => Vec::new(),
    }
}

/// Where a folder the server names is: one of the system's own where it is one (a Documents kept in
/// OneDrive is found there), else the folder of that name in the person's own.
pub fn root(home: &Path, folder: &str) -> PathBuf {
    known(home).into_iter().find(|(name, _)| name == folder).map_or_else(|| home.join(folder), |(_, path)| path)
}

/// Whether a folder the server names is one under the person's own: a name, not a path that climbs
/// out or begins somewhere else.
fn inside(folder: &str) -> bool {
    let path = Path::new(folder);
    !folder.is_empty() && path.is_relative() && path.components().all(|part| matches!(part, std::path::Component::Normal(_)))
}

/// Where a file the server names is, when it is in one of the folders synced now (`Videos/cut.mp4`
/// in `Videos`): nothing for a path outside them, or one that climbs.
pub fn locate(home: &Path, folders: &[String], rel: &str) -> Option<PathBuf> {
    let folder = folders.iter().filter(|folder| inside(folder)).find(|folder| rel.starts_with(&format!("{folder}/")))?;
    let rest = &rel[folder.len() + 1..];
    match inside(rest) {
        true => Some(root(home, folder).join(rest)).filter(|path| path.is_file()),
        false => None,
    }
}

/// Whether the table leaves a folder out of a walk and out of the choices:
/// one it names among `skip.folder`, or a name the skip rules catch (a
/// hidden folder - `.thumbnails`, `.ssh` - is a `skip.begin` of `.`).
fn folder_skipped(name: &str, word: &[Vec<&str>]) -> bool {
    skipped(name, word) || word.iter().any(|cell| cell.first() == Some(&"skip.folder") && cell.get(1).is_some_and(|skip| skip.eq_ignore_ascii_case(name)))
}

/// Whether the table leaves a file out: by how its name begins or ends.
fn skipped(name: &str, word: &[Vec<&str>]) -> bool {
    let name = name.to_lowercase();
    word.iter().any(|cell| match (cell.first(), cell.get(1)) {
        (Some(&"skip.end"), Some(end)) => name.ends_with(&end.to_lowercase()),
        (Some(&"skip.begin"), Some(begin)) => name.starts_with(&begin.to_lowercase()),
        _ => false,
    })
}

/// When a file changed and when it was made, in milliseconds.
pub fn stamps(meta: &std::fs::Metadata) -> (i64, i64) {
    let stamp = |time: std::io::Result<std::time::SystemTime>| time.ok().and_then(|time| time.duration_since(UNIX_EPOCH).ok()).map_or(0, |time| time.as_millis() as i64);
    (stamp(meta.modified()), stamp(meta.created()))
}

/// Every file of a folder the server names, down its folders, up to the most a scan lists.
pub fn files(home: &Path, folder: &str) -> Vec<Entry> {
    let (word, table) = (PTable::read(data::WORK), data::row(data::WORK));
    let most = word.get("most").parse::<usize>().unwrap_or(0);
    let start = root(home, folder);
    let mut out = Vec::new();
    let mut open = vec![start.clone()].into_iter().filter(|_| inside(folder)).collect::<Vec<_>>();
    while let (Some(at), true) = (open.pop(), out.len() < most) {
        for item in std::fs::read_dir(&at).into_iter().flatten().flatten() {
            let (Ok(kind), Ok(meta)) = (item.file_type(), item.metadata()) else { continue };
            let name = item.file_name().to_string_lossy().to_string();
            match (kind.is_dir(), kind.is_file()) {
                // A folder the table leaves out is not walked: what the system or an app keeps
                // (.thumbnails and its kin) synced as if it were the person's work until it was.
                (true, _) if !folder_skipped(&name, &table) => open.push(item.path()),
                (_, true) if !skipped(&name, &table) => {
                    let (mtime, created) = stamps(&meta);
                    let under = item.path().strip_prefix(&start).map(|path| path.components().map(|part| part.as_os_str().to_string_lossy().to_string()).collect::<Vec<_>>().join("/")).unwrap_or_default();
                    out.push(Entry { rel: format!("{folder}/{under}"), abs: item.path(), size: meta.len(), mtime, created });
                }
                _ => {}
            }
        }
    }
    out
}

/// The folders an administrator is shown to choose from, each with how many things it holds at its
/// top: the system's own first, where they are, then the other folders of the person's own. Not the
/// folders the table skips, none that are hidden, and not the person's own folder of a name the
/// system keeps elsewhere.
pub fn found(home: &Path) -> Vec<(String, u64)> {
    let table = data::row(data::WORK);
    let own = known(home);
    let kept: Vec<String> = own.iter().map(|(name, _)| name.to_lowercase()).collect();
    let left = |name: &str| kept.contains(&name.to_lowercase()) || folder_skipped(name, &table);
    let folders = std::fs::read_dir(home).into_iter().flatten().flatten().filter(|item| item.file_type().is_ok_and(|kind| kind.is_dir()));
    let named = folders.map(|item| (item.file_name().to_string_lossy().to_string(), item.path())).filter(|(name, _)| !left(name));
    own.into_iter().chain(named).take(60).map(|(name, path)| (name, std::fs::read_dir(path).map_or(0, |list| list.flatten().count() as u64))).collect()
}
