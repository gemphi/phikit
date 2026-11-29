//! What the system knows of a person's files that a folder walk does not: where its own folders
//! are (a Documents kept in OneDrive is not the empty folder of that name in the person's own), and
//! the picture Explorer draws of a file (a photo, a frame of a video, a page of a document). Off
//! Windows there is neither, and a machine syncs folders by name and sends no pictures.

use std::path::{Path, PathBuf};

/// Where the system keeps one of its own folders, by the id it knows it by
/// (`FDD39AD0-238F-46AF-ADB4-6C85480369C7`, Documents).
#[cfg(target_os = "windows")]
pub fn folder(id: &str) -> Option<PathBuf> {
    use win::Win32::System::Com::CoTaskMemFree;
    use win::Win32::UI::Shell::{KF_FLAG_DEFAULT, SHGetKnownFolderPath};
    let id = win::core::GUID::try_from(id).ok()?;
    // SAFETY: the id lives through the call; the path it hands back is read once and freed by COM's allocator, as it asks.
    unsafe {
        let path = SHGetKnownFolderPath(&id, KF_FLAG_DEFAULT, None).ok()?;
        let read = path.to_string().ok();
        CoTaskMemFree(Some(path.0 as *const _));
        read.map(PathBuf::from).filter(|path| path.is_dir())
    }
}

#[cfg(not(target_os = "windows"))]
pub fn folder(_id: &str) -> Option<PathBuf> {
    None
}

/// Ready this thread to ask the shell for pictures: once, before the first.
#[cfg(target_os = "windows")]
pub fn ready() {
    use win::Win32::System::Com::{COINIT_APARTMENTTHREADED, COINIT_DISABLE_OLE1DDE, CoInitializeEx};
    // SAFETY: called once at the start of a thread of our own, which never leaves the apartment.
    _ = unsafe { CoInitializeEx(None, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE) };
}

#[cfg(not(target_os = "windows"))]
pub fn ready() {}

/// The picture Explorer draws of a file, about `side` pixels on its longer side, as a JPEG of that
/// `quality`; nothing where it has none (it would draw only the icon of the kind).
#[cfg(target_os = "windows")]
pub fn picture(path: &Path, side: i32, quality: u8) -> Option<Vec<u8>> {
    use win::Win32::Foundation::SIZE;
    use win::Win32::Graphics::Gdi::{BI_RGB, BITMAP, BITMAPINFO, BITMAPINFOHEADER, DIB_RGB_COLORS, DeleteObject, GetDC, GetDIBits, GetObjectW, HGDIOBJ, ReleaseDC};
    use win::Win32::UI::Shell::{IShellItemImageFactory, SHCreateItemFromParsingName, SIIGBF_RESIZETOFIT, SIIGBF_THUMBNAILONLY};
    let name = win::core::HSTRING::from(path);
    // SAFETY: each handle is used while it lives and let go once: the bitmap is deleted, the screen's context released.
    let (width, height, bgra) = unsafe {
        let factory: IShellItemImageFactory = SHCreateItemFromParsingName(&name, None).ok()?;
        let bitmap = factory.GetImage(SIZE { cx: side, cy: side }, SIIGBF_THUMBNAILONLY | SIIGBF_RESIZETOFIT).ok()?;
        let object = HGDIOBJ(bitmap.0);
        let mut shape = BITMAP::default();
        let read = GetObjectW(object, std::mem::size_of::<BITMAP>() as i32, Some(&mut shape as *mut BITMAP as *mut _));
        let (width, height) = (shape.bmWidth, shape.bmHeight.abs());
        let mut info = BITMAPINFO {
            bmiHeader: BITMAPINFOHEADER { biSize: std::mem::size_of::<BITMAPINFOHEADER>() as u32, biWidth: width, biHeight: -height, biPlanes: 1, biBitCount: 32, biCompression: BI_RGB.0, ..Default::default() },
            ..Default::default()
        };
        let mut bgra = vec![0u8; (width.max(0) * height.max(0) * 4) as usize];
        let screen = GetDC(None);
        let lines = match (read, bgra.is_empty()) {
            (0, _) | (_, true) => 0,
            _ => GetDIBits(screen, bitmap, 0, height as u32, Some(bgra.as_mut_ptr() as *mut _), &mut info, DIB_RGB_COLORS),
        };
        ReleaseDC(None, screen);
        _ = DeleteObject(object);
        if lines == 0 {
            return None;
        }
        (width as u32, height as u32, bgra)
    };
    let rgb = image::RgbImage::from_fn(width, height, |x, y| {
        let at = ((y * width + x) * 4) as usize;
        image::Rgb([bgra[at + 2], bgra[at + 1], bgra[at]])
    });
    let mut out = Vec::new();
    image::codecs::jpeg::JpegEncoder::new_with_quality(&mut out, quality).encode_image(&rgb).ok()?;
    Some(out)
}

#[cfg(not(target_os = "windows"))]
pub fn picture(_path: &Path, _side: i32, _quality: u8) -> Option<Vec<u8>> {
    None
}
