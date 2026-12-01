//! Renders one packed character's `.usdz` to a PNG, natively, so the actual pixels can be looked
//! at before trusting the same `PModel` call once it runs as wasm in a browser. `yaw`/`pitch`
//! (radians, both default 0) walk the camera round it, the same as a page's own pointer-drag.
fn main() {
    let input = std::env::args().nth(1).expect("usage: render_png <usdz path> <png out path> [size] [yaw] [pitch]");
    let output = std::env::args().nth(2).expect("usage: render_png <usdz path> <png out path> [size] [yaw] [pitch]");
    let size: u32 = std::env::args().nth(3).and_then(|s| s.parse().ok()).unwrap_or(512);
    let yaw: f32 = std::env::args().nth(4).and_then(|s| s.parse().ok()).unwrap_or(0.0);
    let pitch: f32 = std::env::args().nth(5).and_then(|s| s.parse().ok()).unwrap_or(0.0);

    let bytes = std::fs::read(&input).expect("read usdz");
    let model = phigal_view::PModel::open(&bytes).expect("open usdz");
    let rgba = model.frame(size, size, yaw, pitch);
    assert_eq!(rgba.len(), (size * size * 4) as usize, "unexpected pixel buffer size");

    image::RgbaImage::from_raw(size, size, rgba).expect("build image").save(&output).expect("write png");
    println!("wrote {output} ({size}x{size}) yaw={yaw} pitch={pitch}");
}
