//! The one window a phone shows: what gpui's window and the system's
//! loop both hold. The host tells it what happened (a frame is due, a
//! finger moved, a key, the surface went or came back, the screen
//! turned); gpui's side (`window.rs`) reads it and draws through it.

use std::cell::RefCell;
use std::time::Instant;

use gpui::{DevicePixels, DispatchEventResult, KeyDownEvent, KeyUpEvent, Keystroke, Modifiers, Pixels, PlatformInput, PlatformInputHandler, Point, RequestFrameOptions, Size, WindowControlArea, px};
use gpui_wgpu::{GpuContext, WgpuRenderer, WgpuSurfaceConfig};

use crate::host::Surface;
use crate::touch::{Phase, Touch};

#[derive(Default)]
pub(crate) struct Callbacks {
    pub request_frame: Option<Box<dyn FnMut(RequestFrameOptions)>>,
    pub input: Option<Box<dyn FnMut(PlatformInput) -> DispatchEventResult>>,
    pub active_status_change: Option<Box<dyn FnMut(bool)>>,
    pub hover_status_change: Option<Box<dyn FnMut(bool)>>,
    pub resize: Option<Box<dyn FnMut(Size<Pixels>, f32)>>,
    pub moved: Option<Box<dyn FnMut()>>,
    pub should_close: Option<Box<dyn FnMut() -> bool>>,
    pub close: Option<Box<dyn FnOnce()>>,
    pub appearance_changed: Option<Box<dyn FnMut()>>,
    pub hit_test_window_control: Option<Box<dyn FnMut() -> Option<WindowControlArea>>>,
}

pub(crate) struct State {
    pub renderer: WgpuRenderer,
    /// What it draws on, for gpui to ask for its handles.
    pub surface: Surface,
    /// How large it is in points, and how many pixels a point is.
    pub size: Size<Pixels>,
    pub scale: f32,
    /// A size in pixels the surface takes before the next frame.
    pub pending: Option<Size<DevicePixels>>,
    /// Whether there is a surface to draw on: none while the app is away.
    pub live: bool,
    pub active: bool,
    pub mouse: Point<Pixels>,
    pub title: String,
    pub input_handler: Option<PlatformInputHandler>,
}

pub struct Shown {
    pub(crate) state: RefCell<State>,
    pub(crate) callbacks: RefCell<Callbacks>,
    touch: RefCell<Touch>,
    context: GpuContext,
}

/// The surface's settings: opaque, and Mailbox where the phone has it,
/// which never blocks while the app comes and goes.
pub(crate) fn config(size: Size<DevicePixels>) -> WgpuSurfaceConfig {
    WgpuSurfaceConfig { size, transparent: false, preferred_present_mode: Some(gpui_wgpu::wgpu::PresentMode::Mailbox) }
}

/// A size in pixels as points.
fn points(size: Size<DevicePixels>, scale: f32) -> Size<Pixels> {
    Size { width: px(size.width.0 as f32 / scale), height: px(size.height.0 as f32 / scale) }
}

impl Shown {
    /// A window on that surface, drawn by a renderer made on it.
    pub(crate) fn new(context: GpuContext, surface: Surface, scale: f32) -> anyhow::Result<Self> {
        let renderer = WgpuRenderer::new(context.clone(), &surface, config(surface.size), None)?;
        let state = State { renderer, surface, size: points(surface.size, scale), scale, pending: None, live: true, active: true, mouse: Point::default(), title: String::new(), input_handler: None };
        Ok(Self { state: RefCell::new(state), callbacks: RefCell::default(), touch: RefCell::default(), context })
    }

    /// Call one of gpui's callbacks with the slot empty while it runs: one
    /// that comes back into the window finds it so, and is not called twice.
    pub(crate) fn with_callback<C, R>(&self, select: impl Fn(&mut Callbacks) -> &mut Option<C>, invoke: impl FnOnce(&mut C) -> R) -> Option<R> {
        let mut callback = select(&mut self.callbacks.borrow_mut()).take()?;
        let result = invoke(&mut callback);
        *select(&mut self.callbacks.borrow_mut()) = Some(callback);
        Some(result)
    }

    fn send(&self, input: PlatformInput) {
        self.with_callback(|callbacks| &mut callbacks.input, |callback| callback(input));
    }

    /// A frame is due: what the touch does by itself goes first (a pan
    /// coasting, a finger held), then gpui draws it if anything changed.
    pub fn frame(&self) {
        let input = self.touch.borrow_mut().step(Instant::now());
        input.into_iter().for_each(|input| self.send(input));
        let live = self.state.borrow().live;
        live.then(|| self.with_callback(|callbacks| &mut callbacks.request_frame, |callback| callback(RequestFrameOptions { require_presentation: true, force_render: false })));
    }

    /// What a finger did, where, in points, and when the system says it
    /// did: a phone hands touches on in batches, and how fast a finger
    /// went (a fling) is read from when each move was made.
    pub fn feel(&self, id: u64, phase: Phase, at: Point<Pixels>, when: Instant) {
        self.state.borrow_mut().mouse = at;
        let input = self.touch.borrow_mut().feel(id, phase, at, when);
        input.into_iter().for_each(|input| self.send(input));
    }

    /// A key was typed: its name (`a`, `backspace`, `enter`) and the
    /// text it writes, if any.
    pub fn key(&self, key: &str, typed: Option<String>) {
        let keystroke = Keystroke { modifiers: Modifiers::default(), key: key.to_string(), key_char: typed };
        self.send(PlatformInput::KeyDown(KeyDownEvent { keystroke: keystroke.clone(), is_held: false, prefer_character_input: true }));
        self.send(PlatformInput::KeyUp(KeyUpEvent { keystroke }));
    }

    /// The surface has a new size, or the screen a new density.
    pub fn resized(&self, size: Size<DevicePixels>, scale: f32) {
        let points = points(size, scale);
        let same = {
            let mut state = self.state.borrow_mut();
            match (state.size == points, state.scale == scale) {
                (true, true) => true,
                _ => {
                    (state.size, state.scale, state.pending) = (points, scale, Some(size));
                    false
                }
            }
        };
        match same {
            // The same size, but what covers it may have changed (the
            // on-screen keyboard came or went): it is drawn again, so the
            // app lays itself out over what is still seen.
            true => _ = self.with_callback(|callbacks| &mut callbacks.request_frame, |callback| callback(RequestFrameOptions { require_presentation: true, force_render: true })),
            false => _ = self.with_callback(|callbacks| &mut callbacks.resize, |callback| callback(points, scale)),
        }
    }

    /// The system took the surface away: the app went behind another.
    /// The renderer keeps its device and its pictures for when it comes back.
    pub fn lost(&self) {
        let mut state = self.state.borrow_mut();
        state.renderer.unconfigure_surface();
        state.live = false;
    }

    /// A new surface to draw on, after one was lost.
    pub fn gained(&self, surface: Surface, scale: f32) {
        let instance = self.context.borrow().as_ref().map(|context| context.instance.clone());
        let replaced = instance.map(|instance| self.state.borrow_mut().renderer.replace_surface(&surface, config(surface.size), &instance));
        match replaced {
            Some(Ok(())) => {
                let mut state = self.state.borrow_mut();
                (state.live, state.surface) = (true, surface);
            }
            Some(Err(error)) => log::error!("the surface could not be drawn on again: {error:#}"),
            None => log::error!("there is no GPU to draw the surface again with"),
        }
        self.resized(surface.size, scale);
        self.with_callback(|callbacks| &mut callbacks.request_frame, |callback| callback(RequestFrameOptions { require_presentation: true, force_render: true }));
    }

    /// The app came to the front, or went from it.
    pub fn active(&self, active: bool) {
        self.state.borrow_mut().active = active;
        self.with_callback(|callbacks| &mut callbacks.active_status_change, |callback| callback(active));
    }

    /// The system turned dark or light.
    pub fn appearance(&self) {
        self.with_callback(|callbacks| &mut callbacks.appearance_changed, |callback| callback());
    }
}
