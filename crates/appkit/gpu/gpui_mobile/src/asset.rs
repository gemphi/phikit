//! The files an Android package carries (its `assets/`), which only
//! the asset manager reads: copied out into the app's own folder, so
//! what reads files from a folder finds them there.

/// Copy the files the package carries (its `assets/`) into the app's
/// own folder, so what reads files from a folder finds them there. The
/// package cannot list its folders, so `list` (one path a line, itself
/// one of the assets) names them. Done again only when the list changed.
pub fn unpack(list: &str, into: &std::path::Path) -> std::io::Result<()> {
    let app = crate::android::app().ok_or_else(|| std::io::Error::other("no activity"))?;
    let manager = app.asset_manager();
    let read = |name: &str| -> std::io::Result<Vec<u8>> {
        let name = std::ffi::CString::new(name).map_err(std::io::Error::other)?;
        let mut asset = manager.open(&name).ok_or_else(|| std::io::Error::other("not in the package"))?;
        asset.buffer().map(<[u8]>::to_vec)
    };
    let wanted = read(list)?;
    let stamp = into.join(list);
    if std::fs::read(&stamp).ok().as_deref() == Some(wanted.as_slice()) {
        return Ok(());
    }
    for name in String::from_utf8_lossy(&wanted).lines().filter(|line| !line.is_empty()) {
        let to = into.join(name);
        to.parent().map(std::fs::create_dir_all).transpose()?;
        std::fs::write(&to, read(name)?)?;
    }
    std::fs::write(stamp, wanted)
}
