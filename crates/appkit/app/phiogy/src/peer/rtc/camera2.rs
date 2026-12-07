//! Android's own camera2 (`libcamera2ndk`) and its image reader
//! (`libmediandk`), as Rust sees them: the handles, the callbacks, the
//! calls `lens.rs` makes, and what a camera says of itself. Nothing
//! here opens a camera.

use std::ffi::{CStr, CString, c_char, c_int, c_void};

/// Android's tags: which way a lens faces, how the sensor is turned,
/// and the sizes a camera gives (`NdkCameraMetadataTags.h`).
const FACING: u32 = (8 << 16) + 5;
const ORIENTATION: u32 = (14 << 16) + 14;
const SIZES: u32 = (13 << 16) + 10;
/// A front lens, as the facing tag says it; a size that is an output.
const FRONT: u8 = 0;
const OUTPUT: i32 = 0;
/// Pictures as a plane of light and planes of colour, 4:2:0.
pub const YUV: i32 = 0x23;
/// The request a preview is made with.
pub const PREVIEW: c_int = 1;
/// Android's word for all well, and for a reader with no picture yet.
pub const OK: c_int = 0;
pub const EMPTY: c_int = -30001;

#[repr(C)]
pub struct IdList {
    count: c_int,
    id: *const *const c_char,
}
/// What Android writes for a tag asked of a camera: the tag and its
/// kind again (read by Android, not here), how many values, and where.
#[repr(C)]
pub struct Entry {
    #[allow(dead_code)]
    tag: u32,
    #[allow(dead_code)]
    kind: u8,
    count: u32,
    data: *const c_void,
}
#[repr(C)]
pub struct DeviceCallbacks {
    pub context: *mut c_void,
    pub gone: Option<unsafe extern "C" fn(*mut c_void, *mut c_void)>,
    pub error: Option<unsafe extern "C" fn(*mut c_void, *mut c_void, c_int)>,
}
#[repr(C)]
pub struct SessionCallbacks {
    pub context: *mut c_void,
    pub closed: Option<unsafe extern "C" fn(*mut c_void, *mut c_void)>,
    pub ready: Option<unsafe extern "C" fn(*mut c_void, *mut c_void)>,
    pub active: Option<unsafe extern "C" fn(*mut c_void, *mut c_void)>,
}

#[link(name = "camera2ndk")]
unsafe extern "C" {
    pub fn ACameraManager_create() -> *mut c_void;
    pub fn ACameraManager_delete(manager: *mut c_void);
    fn ACameraManager_getCameraIdList(manager: *mut c_void, list: *mut *mut IdList) -> c_int;
    fn ACameraManager_deleteCameraIdList(list: *mut IdList);
    fn ACameraManager_getCameraCharacteristics(manager: *mut c_void, id: *const c_char, metadata: *mut *mut c_void) -> c_int;
    fn ACameraMetadata_getConstEntry(metadata: *const c_void, tag: u32, entry: *mut Entry) -> c_int;
    fn ACameraMetadata_free(metadata: *mut c_void);
    pub fn ACameraManager_openCamera(manager: *mut c_void, id: *const c_char, callbacks: *mut DeviceCallbacks, device: *mut *mut c_void) -> c_int;
    pub fn ACameraDevice_close(device: *mut c_void) -> c_int;
    pub fn ACameraDevice_createCaptureRequest(device: *const c_void, template: c_int, request: *mut *mut c_void) -> c_int;
    pub fn ACameraDevice_createCaptureSession(device: *mut c_void, outputs: *const c_void, callbacks: *const SessionCallbacks, session: *mut *mut c_void) -> c_int;
    pub fn ACaptureRequest_free(request: *mut c_void);
    pub fn ACameraOutputTarget_create(window: *mut c_void, target: *mut *mut c_void) -> c_int;
    pub fn ACameraOutputTarget_free(target: *mut c_void);
    pub fn ACaptureRequest_addTarget(request: *mut c_void, target: *const c_void) -> c_int;
    pub fn ACaptureSessionOutputContainer_create(container: *mut *mut c_void) -> c_int;
    pub fn ACaptureSessionOutputContainer_free(container: *mut c_void);
    pub fn ACaptureSessionOutput_create(window: *mut c_void, output: *mut *mut c_void) -> c_int;
    pub fn ACaptureSessionOutput_free(output: *mut c_void);
    pub fn ACaptureSessionOutputContainer_add(container: *mut c_void, output: *const c_void) -> c_int;
    pub fn ACameraCaptureSession_setRepeatingRequest(session: *mut c_void, callbacks: *mut c_void, count: c_int, requests: *mut *mut c_void, sequence: *mut c_int) -> c_int;
    pub fn ACameraCaptureSession_stopRepeating(session: *mut c_void) -> c_int;
    pub fn ACameraCaptureSession_close(session: *mut c_void);
}

#[link(name = "mediandk")]
unsafe extern "C" {
    pub fn AImageReader_new(width: i32, height: i32, format: i32, held: i32, reader: *mut *mut c_void) -> c_int;
    pub fn AImageReader_delete(reader: *mut c_void);
    pub fn AImageReader_getWindow(reader: *mut c_void, window: *mut *mut c_void) -> c_int;
    pub fn AImageReader_acquireLatestImage(reader: *mut c_void, image: *mut *mut c_void) -> c_int;
    pub fn AImage_delete(image: *mut c_void);
    pub fn AImage_getPlaneRowStride(image: *const c_void, plane: c_int, stride: *mut i32) -> c_int;
    pub fn AImage_getPlanePixelStride(image: *const c_void, plane: c_int, stride: *mut i32) -> c_int;
    pub fn AImage_getPlaneData(image: *const c_void, plane: c_int, data: *mut *mut u8, length: *mut c_int) -> c_int;
}

pub unsafe extern "C" fn nothing(_: *mut c_void, _: *mut c_void) {}
pub unsafe extern "C" fn failed(_: *mut c_void, _: *mut c_void, error: c_int) {
    eprintln!("the camera failed: {error}");
}

/// Android's answer as an error, where it is not all well.
pub fn said(status: c_int) -> Result<(), String> {
    match status {
        OK => Ok(()),
        other => Err(other.to_string()),
    }
}

/// A camera as the phone lists it: its id, whether it faces front, how
/// its sensor is turned, and the sizes it gives pictures at.
pub struct Lens {
    pub id: CString,
    pub front: bool,
    pub turn: i32,
    pub size: Vec<(u32, u32)>,
}

/// What a camera says of itself, by a tag, as `count` values.
unsafe fn entry<T: Copy>(metadata: *const c_void, tag: u32) -> Vec<T> {
    let mut found = Entry { tag, kind: 0, count: 0, data: std::ptr::null() };
    match unsafe { ACameraMetadata_getConstEntry(metadata, tag, &mut found) } {
        OK if !found.data.is_null() => unsafe { std::slice::from_raw_parts(found.data as *const T, found.count as usize).to_vec() },
        _ => Vec::new(),
    }
}

/// Every camera the phone lists, in its order.
pub fn lenses(manager: *mut c_void) -> Vec<Lens> {
    let mut list: *mut IdList = std::ptr::null_mut();
    if unsafe { ACameraManager_getCameraIdList(manager, &mut list) } != OK || list.is_null() {
        return Vec::new();
    }
    let ids: Vec<CString> = (0..unsafe { (*list).count } as usize).map(|index| unsafe { CStr::from_ptr(*(*list).id.add(index)) }.to_owned()).collect();
    unsafe { ACameraManager_deleteCameraIdList(list) };
    let one = |id: CString| {
        let mut metadata: *mut c_void = std::ptr::null_mut();
        if unsafe { ACameraManager_getCameraCharacteristics(manager, id.as_ptr(), &mut metadata) } != OK || metadata.is_null() {
            return Lens { id, front: false, turn: 0, size: Vec::new() };
        }
        let facing: Vec<u8> = unsafe { entry(metadata, FACING) };
        let turn: Vec<i32> = unsafe { entry(metadata, ORIENTATION) };
        let sizes: Vec<i32> = unsafe { entry(metadata, SIZES) };
        unsafe { ACameraMetadata_free(metadata) };
        let size = sizes.chunks_exact(4).filter(|four| four[0] == YUV && four[3] == OUTPUT).map(|four| (four[1] as u32, four[2] as u32)).collect();
        Lens { id, front: facing.first() == Some(&FRONT), turn: turn.first().copied().unwrap_or_default(), size }
    };
    ids.into_iter().map(one).collect()
}
