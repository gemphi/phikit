//! The phone's camera, through Android's own camera2 and its image
//! reader (`camera2.rs`): the one chosen in the call, or the front one,
//! as a call shows a face. It is open only while the camera is on in a
//! call: turned off, the device is closed, so its light goes out.
//!
//! The camera is read on a thread of its own, a picture at a time, as
//! the phone gives it (a plane of light and planes of colour, 4:2:0),
//! at the size nearest what `data/peer.tsv` asks of a camera. Each is
//! sent as a plane of light and a plane of colour, turned as the
//! sensor stands, and shown in the window as a mirror shows it.

use std::ffi::{c_int, c_void};
use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering};

use appkit::service::PTable;
use libwebrtc::peer_connection_factory::native::PeerConnectionFactoryExt;
use libwebrtc::video_frame::{NV12Buffer, VideoFrame, VideoRotation};
use libwebrtc::video_source::VideoResolution;
use libwebrtc::video_source::native::NativeVideoSource;
use libwebrtc::video_track::RtcVideoTrack;

use super::camera2::*;
use super::link::Kit;
use super::sent::{Hold, Slot, film};
use crate::data;

/// How many pictures the reader holds at once.
const HELD: i32 = 3;

/// What a camera is called, as the peer table says a front and a back one.
fn called(table: &PTable, lens: &Lens, index: usize) -> String {
    match lens.front {
        true => table.get("lens.front").to_string(),
        false => table.get("lens.back").replace("{n}", &(index + 1).to_string()),
    }
}

/// The names of the phone's cameras, in the phone's order.
pub fn list() -> Vec<String> {
    let table = PTable::read(data::PEER);
    let manager = unsafe { ACameraManager_create() };
    let named = lenses(manager).iter().enumerate().map(|(index, lens)| called(&table, lens, index)).collect();
    unsafe { ACameraManager_delete(manager) };
    named
}

/// The size nearest, from above, what the table asks of a camera; the
/// largest where none is as large.
fn fit(lens: &Lens, (width, height): (u32, u32)) -> Option<(u32, u32)> {
    let large = lens.size.iter().copied().filter(|(w, h)| *w >= width && *h >= height).min_by_key(|(w, h)| w * h);
    large.or_else(|| lens.size.iter().copied().max_by_key(|(w, h)| w * h))
}

/// A camera open: what is let go when it is closed, in the order Android wants.
struct Open {
    device: *mut c_void,
    reader: *mut c_void,
    session: *mut c_void,
    request: *mut c_void,
    target: *mut c_void,
    output: *mut c_void,
    container: *mut c_void,
}

/// Open the camera at that size and have it give pictures without end.
unsafe fn begin(manager: *mut c_void, lens: &Lens, (width, height): (u32, u32)) -> Result<Open, String> {
    let mut callbacks = DeviceCallbacks { context: std::ptr::null_mut(), gone: Some(nothing), error: Some(failed) };
    let state = SessionCallbacks { context: std::ptr::null_mut(), closed: Some(nothing), ready: Some(nothing), active: Some(nothing) };
    let (mut window, mut open) = (std::ptr::null_mut(), Open { device: std::ptr::null_mut(), reader: std::ptr::null_mut(), session: std::ptr::null_mut(), request: std::ptr::null_mut(), target: std::ptr::null_mut(), output: std::ptr::null_mut(), container: std::ptr::null_mut() });
    unsafe {
        said(ACameraManager_openCamera(manager, lens.id.as_ptr(), &mut callbacks, &mut open.device))?;
        said(AImageReader_new(width as i32, height as i32, YUV, HELD, &mut open.reader))?;
        said(AImageReader_getWindow(open.reader, &mut window))?;
        said(ACameraOutputTarget_create(window, &mut open.target))?;
        said(ACaptureSessionOutput_create(window, &mut open.output))?;
        said(ACaptureSessionOutputContainer_create(&mut open.container))?;
        said(ACaptureSessionOutputContainer_add(open.container, open.output))?;
        said(ACameraDevice_createCaptureRequest(open.device, PREVIEW, &mut open.request))?;
        said(ACaptureRequest_addTarget(open.request, open.target))?;
        said(ACameraDevice_createCaptureSession(open.device, open.container, &state, &mut open.session))?;
        said(ACameraCaptureSession_setRepeatingRequest(open.session, std::ptr::null_mut(), 1, &mut open.request, std::ptr::null_mut()))?;
    }
    Ok(open)
}

/// Close the camera: its light goes out.
unsafe fn end(open: Open) {
    unsafe {
        _ = ACameraCaptureSession_stopRepeating(open.session);
        ACameraCaptureSession_close(open.session);
        ACaptureRequest_free(open.request);
        ACameraOutputTarget_free(open.target);
        ACaptureSessionOutputContainer_free(open.container);
        ACaptureSessionOutput_free(open.output);
        _ = ACameraDevice_close(open.device);
        AImageReader_delete(open.reader);
    }
}

/// The next picture as a plane of light and a plane of colour pairs,
/// each row `width` wide; `None` when the reader has none yet.
unsafe fn next(reader: *mut c_void, (width, height): (u32, u32)) -> Result<Option<(Vec<u8>, Vec<u8>)>, String> {
    let mut image: *mut c_void = std::ptr::null_mut();
    match unsafe { AImageReader_acquireLatestImage(reader, &mut image) } {
        EMPTY => return Ok(None),
        status => said(status)?,
    }
    let plane = |index: c_int| -> Result<(&[u8], usize, usize), String> {
        let (mut data, mut length, mut row, mut point) = (std::ptr::null_mut::<u8>(), 0, 0, 0);
        unsafe {
            said(AImage_getPlaneData(image, index, &mut data, &mut length))?;
            said(AImage_getPlaneRowStride(image, index, &mut row))?;
            said(AImage_getPlanePixelStride(image, index, &mut point))?;
            Ok((std::slice::from_raw_parts(data, length as usize), row as usize, point as usize))
        }
    };
    let taken = (|| {
        let (light, row, _) = plane(0)?;
        let (u, row_u, point) = plane(1)?;
        let (v, _, _) = plane(2)?;
        let (wide, high) = (width as usize, height as usize);
        // `count` rows of `each` bytes, a row at every `stride`; a short last row is padded.
        let rows = |data: &[u8], stride: usize, count: usize, each: usize| -> Vec<u8> {
            (0..count).flat_map(|at| data.get(at * stride..).unwrap_or_default().iter().copied().chain(std::iter::repeat(0)).take(each).collect::<Vec<u8>>()).collect()
        };
        let light = rows(light, row, high, wide);
        // Colour comes either as one plane of pairs, or as two planes to pair up.
        let colour = match point {
            2 => rows(u, row_u, high / 2, wide),
            _ => rows(u, row_u, high / 2, wide / 2).iter().zip(rows(v, row_u, high / 2, wide / 2).iter()).flat_map(|(u, v)| [*u, *v]).collect(),
        };
        Ok((light, colour))
    })();
    unsafe { AImage_delete(image) };
    taken.map(Some)
}

/// Turn a picture of four bytes a point by a quarter, half or three
/// quarters, as the sensor stands; its width and height after.
fn turn(pixel: &[u8], (width, height): (u32, u32), degrees: i32) -> (Vec<u8>, u32, u32) {
    let (w, h) = (width as usize, height as usize);
    let at = |x: usize, y: usize| &pixel[(y * w + x) * 4..(y * w + x) * 4 + 4];
    match degrees.rem_euclid(360) {
        90 => ((0..w).flat_map(|y| (0..h).rev().map(move |x| (x, y))).flat_map(|(x, y)| at(y, x).to_vec()).collect(), height, width),
        180 => ((0..h).rev().flat_map(|y| (0..w).rev().map(move |x| (x, y))).flat_map(|(x, y)| at(x, y).to_vec()).collect(), width, height),
        270 => ((0..w).rev().flat_map(|y| (0..h).map(move |x| (x, y))).flat_map(|(x, y)| at(y, x).to_vec()).collect(), height, width),
        _ => (pixel.to_vec(), width, height),
    }
}

/// How the library is told the picture is turned.
fn rotation(degrees: i32) -> VideoRotation {
    match degrees.rem_euclid(360) {
        90 => VideoRotation::VideoRotation90,
        180 => VideoRotation::VideoRotation180,
        270 => VideoRotation::VideoRotation270,
        _ => VideoRotation::VideoRotation0,
    }
}

/// The camera's thread: open the one chosen, or the front one, or the
/// first, say how that went, and read it until told to stop.
fn read(kit: Arc<Kit>, went: std::sync::mpsc::Sender<Result<NativeVideoSource, String>>, stop: Arc<AtomicBool>, name: String) {
    let (set, table) = (&kit.set, PTable::read(data::PEER));
    // What sends pictures is made inside the engine's runtime.
    let _inside = kit.handle.enter();
    let chosen = kit.state.chose(set.word("pick.camera"));
    let manager = unsafe { ACameraManager_create() };
    let all = lenses(manager);
    let lens = all.iter().enumerate().find(|(index, lens)| !chosen.is_empty() && called(&table, lens, *index) == chosen).map(|(_, lens)| lens);
    let lens = lens.or_else(|| all.iter().find(|lens| lens.front)).or(all.first());
    let size = lens.and_then(|lens| fit(lens, (set.count("width") as u32, set.count("height") as u32)));
    let opened = lens.zip(size).ok_or_else(|| set.word("none").to_string()).and_then(|(lens, size)| unsafe { begin(manager, lens, size) }.map(|open| (open, size, lens.turn)));
    let source = opened.as_ref().map(|(_, size, _)| NativeVideoSource::new(VideoResolution { width: size.0, height: size.1 }, false)).map_err(String::clone);
    _ = went.send(source.clone());
    if let (Ok((open, size, degrees)), Ok(source)) = (opened, source) {
        let (width, height) = size;
        while !stop.load(Ordering::SeqCst) {
            let Ok(Some((light, colour))) = (unsafe { next(open.reader, size) }) else {
                std::thread::sleep(super::mic::LOOK / 2);
                continue;
            };
            let mut buffer = NV12Buffer::new(width, height);
            let (stride, stride_colour) = buffer.strides();
            let (to_light, to_colour) = buffer.data_mut();
            light.chunks_exact(width as usize).zip(to_light.chunks_mut(stride as usize)).for_each(|(from, to)| to[..from.len()].copy_from_slice(from));
            colour.chunks_exact(width as usize).zip(to_colour.chunks_mut(stride_colour as usize)).for_each(|(from, to)| to[..from.len()].copy_from_slice(from));
            source.capture_frame(&VideoFrame { rotation: rotation(degrees), timestamp_us: 0, buffer });
            let (shown, wide, high) = turn(&super::camera::mirror(&light, &colour, size), size, degrees);
            kit.film.show(&name, wide, high, shown);
        }
        unsafe { end(open) };
    }
    unsafe { ACameraManager_delete(manager) };
}

/// Open the phone's camera and send its pictures: what keeps it open,
/// and its track. `Err` with why, where there is none or the phone
/// refuses it (the person has not given leave, say).
pub fn open(kit: &Arc<Kit>) -> Result<(Hold, RtcVideoTrack), String> {
    let set = &kit.set;
    let name = film(set, set.word("film.own"), set.word(Slot::Picture.stream()));
    let (went, how) = std::sync::mpsc::channel();
    let stop = Arc::new(AtomicBool::new(false));
    let (inside, flag, shown) = (Arc::clone(kit), Arc::clone(&stop), name.clone());
    let thread = std::thread::Builder::new().spawn(move || read(inside, went, flag, shown)).map_err(|error| error.to_string())?;
    let hold = Hold::thread(stop, thread).shown(&kit.film, name);
    let source = how.recv().map_err(|error| error.to_string())??;
    Ok((hold, kit.factory.create_video_track(set.word(Slot::Picture.track()), source)))
}
