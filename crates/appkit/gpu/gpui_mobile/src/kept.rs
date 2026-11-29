//! A file the person keeps. A phone has no dialog that asks where a
//! copy goes: it goes where the phone keeps what was downloaded (the
//! host's `kept`), under the name it came with. A name already there is
//! not written over: the copy is numbered, as a browser numbers a
//! second download of the same file, `name (2).ending`.

use std::path::{Path, PathBuf};

/// A path in `folder` for a file of that name that nothing stands at.
pub fn free(folder: &Path, name: &str) -> PathBuf {
    let named = Path::new(name);
    let stem = named.file_stem().map_or_else(|| name.to_string(), |stem| stem.to_string_lossy().to_string());
    let ending = named.extension().map(|ending| format!(".{}", ending.to_string_lossy())).unwrap_or_default();
    std::iter::once(folder.join(name))
        .chain((2..).map(|count| folder.join(format!("{stem} ({count}){ending}"))))
        .find(|path| !path.exists())
        .unwrap_or_else(|| folder.join(name))
}
