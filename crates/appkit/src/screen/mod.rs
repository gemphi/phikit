//! The screen: an app's stage in a real window. This folder is the one
//! place in appkit that names gpui; `pui` draws on a sheet and never
//! learns what shows it. The window is opened as gpui's `hello_world`
//! example opens one (`gpu/examples/hello_world.rs`), and gpui picks the
//! system from the target: Windows, macOS, Linux, the web, or a phone
//! (Android and iOS, `gpu/gpui_mobile`; its start is `phone.rs`).
//!
//! Where the app's theme gives the window a caption, on Windows the
//! system's own title bar is left out and the caption stands in its
//! place: the screen tells the system where on it the window is moved
//! by and where its three buttons are. On the other systems the
//! system's bar stays, over the caption.
//!
//! The window's size decides the mode: narrowed below the width
//! `data/mode.tsv` gives, the same stage is laid out as a mobile one.

pub mod album;
pub mod errand;
mod gauge;
pub mod key;
pub mod phone;
mod outline;
pub(crate) mod play;
mod source;
mod tone;

use std::borrow::Cow;
use std::rc::Rc;

use gpui::{App, Bounds, Context, FocusHandle, IntoElement, KeyDownEvent, MouseButton, MouseDownEvent, MouseExitEvent, MouseMoveEvent, MouseUpEvent, Render, ScrollWheelEvent, TitlebarOptions, TouchPhase, Window, WindowBackgroundAppearance, WindowBounds, WindowControlArea, WindowOptions, canvas, div, prelude::*, px, size};

use crate::pui::core::{PAsset, PEvent, PGlass, PMode, PPoint, PSheet, PSize};
use crate::pui::window::{PCaption, PGrip, PStage};
use play::Type;

/// The theme's tokens for the window a stage opens in.
pub const WIDTH: &str = "window.width";
pub const HEIGHT: &str = "window.height";
/// The word tokens for the typeface: its family, and its file among the
/// app's assets.
pub const FACE: &str = "text.face";
pub const FILE: &str = "text.file";
/// How many thousandths of a second pass before a window that only
/// waits is looked at again.
pub const BEAT: &str = "screen.beat";
/// The shortest a beat is, in thousandths of a second: a frame.
const FRAME: u64 = 16;
/// Where the pointer is once it has left the window: far off every part,
/// so nothing is under it.
const NOWHERE: f32 = -1.0e6;

/// A stage in a window.
pub struct PScreen {
    stage: PStage,
    focus: FocusHandle,
    /// Whether the window was last told to let what is behind it show.
    glass: Option<bool>,
    /// The pictures it has shown.
    album: album::Album,
    /// Whether a look after the theme's beat was asked for and has not
    /// come yet.
    resting: bool,
    /// The phone's keyboard: whether it is shown, where the person pressed since the last frame, and whether the
    /// window was in front. It is shown when a press on a line gave it the keys (a line that has them by itself, as a
    /// page opens, waits for a press on it, as a phone's apps do), kept while a line has them, put away when none does,
    /// and shown again on coming back, since a phone puts it away when the app leaves.
    keyboard: bool,
    pressed: Option<PPoint>,
    front: bool,
    /// Whether a caret was drawn last frame: one that newly appears (a
    /// step of a flow opens on its line) brings the keyboard up by
    /// itself.
    caret: bool,
    /// How much of the screen's foot the system had when last drawn (its
    /// bar, or the keyboard), and how many frames are still drawn by
    /// themselves while a keyboard slides in or away.
    foot: f32,
    settle: u8,
    /// How wide each line of text was set, kept from frame to frame.
    gauge: gauge::Gauge,
    /// Whether a gesture is going on: a finger drawn across a phone, or
    /// two across a trackpad, said by the system from its start to its
    /// end. A mouse's wheel turns with no start or end.
    gesture: bool,
}

impl PScreen {
    fn press(&mut self, event: &MouseDownEvent, _: &mut Window, cx: &mut Context<Self>) {
        let at = PPoint::new(event.position.x.as_f32(), event.position.y.as_f32());
        self.stage.send(&PEvent::PointerDown(at));
        self.pressed = Some(at);
        cx.notify();
    }

    /// The right button, or a finger held still: a hold on what is under it.
    fn hold(&mut self, event: &MouseDownEvent, _: &mut Window, cx: &mut Context<Self>) {
        let at = PPoint::new(event.position.x.as_f32(), event.position.y.as_f32());
        if self.stage.send(&PEvent::PointerHold(at)) {
            cx.notify();
        }
    }

    /// The button let go: what was held down is held no more.
    fn lift(&mut self, event: &MouseUpEvent, _: &mut Window, cx: &mut Context<Self>) {
        let at = PPoint::new(event.position.x.as_f32(), event.position.y.as_f32());
        if self.stage.send(&PEvent::PointerUp(at)) {
            cx.notify();
        }
    }

    /// Most parts take no notice of where the pointer is: the window is
    /// drawn again only for one that did.
    fn hover(&mut self, event: &MouseMoveEvent, _: &mut Window, cx: &mut Context<Self>) {
        let at = PPoint::new(event.position.x.as_f32(), event.position.y.as_f32());
        if self.stage.send(&PEvent::PointerMove(at)) {
            cx.notify();
        }
    }

    /// The pointer left the window (on a phone, the finger lifted): what
    /// lit under it goes out, as it would were the pointer moved off it.
    /// A button still held keeps its part, as a drag out of the window does.
    fn leave(&mut self, event: &MouseExitEvent, _: &mut Window, cx: &mut Context<Self>) {
        if event.pressed_button.is_none() && self.stage.send(&PEvent::PointerMove(PPoint::new(NOWHERE, NOWHERE))) {
            cx.notify();
        }
    }

    fn wheel(&mut self, event: &ScrollWheelEvent, window: &mut Window, cx: &mut Context<Self>) {
        let (at, by) = (event.position, event.delta.pixel_delta(window.line_height()));
        let (at, by) = (PPoint::new(at.x.as_f32(), at.y.as_f32()), PPoint::new(by.x.as_f32(), by.y.as_f32()));
        let gesture = match event.touch_phase {
            TouchPhase::Started => true,
            TouchPhase::Moved => self.gesture,
            TouchPhase::Ended | TouchPhase::Cancelled => false,
        };
        let drawn = gesture || self.gesture;
        self.gesture = gesture;
        // A gesture's move is first a drag (a map takes it as a pan), and
        // what nothing took is a wheel's turn, as before (a list scrolls).
        // A turn that moves nothing, at the end of a list, draws nothing.
        let taken = drawn && self.stage.send(&PEvent::Drag(at, by));
        if taken || self.stage.send(&PEvent::Scroll(at, by)) {
            cx.notify();
        }
    }

    fn key(&mut self, event: &KeyDownEvent, _: &mut Window, cx: &mut Context<Self>) {
        let stroke = &event.keystroke;
        // Control with Alt is how some keyboards write a letter, not a chord.
        let chord = stroke.modifiers.secondary() && !stroke.modifiers.alt;
        let typed = key::typed(&stroke.key, stroke.key_char.as_deref(), chord, || cx.read_from_clipboard().and_then(|item| item.text()));
        typed.into_iter().for_each(|key| _ = self.stage.send(&PEvent::KeyDown(key)));
        cx.notify();
    }
}

impl Render for PScreen {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let view = window.viewport_size();
        let size = PSize { width: view.width.as_f32(), height: view.height.as_f32() };
        let look = Rc::clone(self.stage.theme());
        // A look on Auto follows the system's light and dark.
        let dark = matches!(window.appearance(), gpui::WindowAppearance::Dark | gpui::WindowAppearance::VibrantDark);
        if look.system(dark) {
            window.request_animation_frame();
        }
        // A look with a window of glass has the system blur what is
        // behind the window; the window is told when the look changes.
        let glass = PGlass::window(look.as_ref());
        if self.glass.replace(glass) != Some(glass) {
            window.set_background_appearance(match glass {
                true => WindowBackgroundAppearance::Blurred,
                false => WindowBackgroundAppearance::Opaque,
            });
        }
        // What the parts asked for that only the system can do is done
        // now: every event that could ask is followed by a frame.
        self.stage.errand().into_iter().for_each(|deed| errand::run(deed, cx));
        // While a view has more to come by itself, another frame follows
        // at once. One that only watches something outside is asked on
        // the theme's beat whether that changed, and only then is the
        // window drawn again: one such watch runs at a time.
        match (self.stage.tick(), self.stage.beat() && !self.resting) {
            (true, _) => window.request_animation_frame(),
            (false, true) => {
                self.resting = true;
                self.stage.turned();
                let pause = std::time::Duration::from_millis((look.size(BEAT).unwrap_or_default() as u64).max(FRAME));
                cx.spawn(async move |screen, cx| {
                    loop {
                        cx.background_executor().timer(pause).await;
                        // An app gone while this waited (a phone closed its window) is left alone.
                        let turned = cx.alive().then(|| {
                            screen.update(cx, |screen, cx| {
                                let turned = screen.stage.turned();
                                turned.then(|| {
                                    screen.resting = false;
                                    cx.notify();
                                });
                                turned
                            })
                        });
                        match turned {
                            Some(Ok(false)) => {}
                            _ => break,
                        }
                    }
                })
                .detach();
            }
            (false, false) => {}
        }
        // On a phone the window runs under the camera's cutout: what it
        // shows is laid under that, in points.
        self.stage.inset(phone::inset() / window.scale_factor());
        // And over what the system has at the screen's foot, its bar or
        // the keyboard while it is up: a phone's window is the whole
        // screen and is not made smaller for a keyboard, so a line being
        // typed in at the foot would be under it (the user, 6 December
        // 2026: "it's not showing the input as you type").
        let (whole, foot) = (size, phone::foot() / window.scale_factor());
        let size = PSize { height: (size.height - foot).max(0.0), ..size };
        if std::mem::replace(&mut self.foot, foot) != foot {
            self.settle = SETTLE;
        }
        self.stage.lay(size, PMode::of_width(size.width));
        let face = Type::of(look.as_ref());
        let gauge = |text: &str| self.gauge.width(text, &face, look.as_ref(), window);
        let album = self.album.clone();
        let known = |name: &str| album.size(name).map(|(width, height)| PSize { width, height });
        let tone = |name: &str, fit| album.tone(name, fit);
        let mut sheet = PSheet::gauged(look.as_ref(), &gauge).sized(&known).toned(&tone);
        // The window's ground runs under what the system has at the foot.
        if foot > 0.0 {
            crate::pui::core::light::ground(&mut sheet, crate::pui::core::PRect::new(0.0, 0.0, whole.width, whole.height));
        }
        self.stage.draw(&mut sheet);
        // A press on the caret's line: within a line's height of it, up or down.
        let on = |caret: crate::pui::core::PRect| self.pressed.is_some_and(|at| (at.y - caret.center().y).abs() <= caret.size.height * 2.0);
        let fresh = sheet.caret.is_some() && !self.caret;
        self.caret = sheet.caret.is_some();
        let (front, want) = (window.is_window_active(), sheet.caret.is_some_and(|caret| self.keyboard || on(caret) || fresh));
        if want != self.keyboard || (front && !self.front && want) {
            phone::keyboard(want);
            self.settle = SETTLE;
        }
        // A keyboard takes a moment to come up or go: the frames until
        // then are drawn without being asked, each laid over what it has.
        if self.settle > 0 {
            self.settle -= 1;
            window.request_animation_frame();
        }
        (self.keyboard, self.pressed, self.front) = (want, None, front);
        let mark = sheet.mark;
        let paint = move |window: &mut Window, cx: &mut App| {
            // A frame of a moving picture that is no longer shown is let
            // go: the renderer keeps what it was given until told.
            album.stale().into_iter().for_each(|old| _ = window.drop_image(old));
            play::play(&mark, &face, &album, window, cx);
            // A picture still being decoded is drawn in a frame to come,
            // and one that moves has another frame coming.
            if album.waiting() || album.moving() {
                window.request_animation_frame();
            }
        };
        let paint = canvas(|_, _, _| {}, move |_, _, window, cx| paint(window, cx)).size_full();
        // Over the picture, the places on the caption that are the
        // system's: a press there never reaches the stage.
        let grip = self.stage.grip().into_iter().map(|(rect, grip)| {
            let area = match grip {
                PGrip::Drag => WindowControlArea::Drag,
                PGrip::Min => WindowControlArea::Min,
                PGrip::Max => WindowControlArea::Max,
                PGrip::Close => WindowControlArea::Close,
            };
            div().absolute().left(px(rect.origin.x)).top(px(rect.origin.y)).w(px(rect.size.width)).h(px(rect.size.height)).window_control_area(area)
        });
        // And a hand where a press does something; where a part is
        // resized from, the cursor for that.
        let hand = self.stage.hand().into_iter().map(|rect| div().absolute().left(px(rect.origin.x)).top(px(rect.origin.y)).w(px(rect.size.width)).h(px(rect.size.height)).cursor_pointer());
        let edge = self.stage.edge().into_iter().map(|rect| div().absolute().left(px(rect.origin.x)).top(px(rect.origin.y)).w(px(rect.size.width)).h(px(rect.size.height)).cursor_col_resize());
        div().size_full().relative().track_focus(&self.focus).on_mouse_down(MouseButton::Left, cx.listener(Self::press)).on_mouse_down(MouseButton::Right, cx.listener(Self::hold)).on_mouse_up(MouseButton::Left, cx.listener(Self::lift)).on_mouse_move(cx.listener(Self::hover)).on_mouse_exit(cx.listener(Self::leave)).on_scroll_wheel(cx.listener(Self::wheel)).on_key_down(cx.listener(Self::key)).child(paint).children(hand).children(edge).children(grip)
    }
}

/// Say that something went wrong: in the log, which a browser shows in its
/// console, and at a desk on stderr as well.
pub(crate) fn warn(text: &str) {
    log::error!("{text}");
    #[cfg(not(target_family = "wasm"))]
    eprintln!("{text}");
}

/// What a browser needs before an app runs in it: its panics and its log
/// in the console. At a desk there is nothing to do.
pub fn init() {
    #[cfg(target_family = "wasm")]
    gpui_platform::web_init();
}

/// How many frames are drawn by themselves after a phone's keyboard is
/// asked for or put away, while it slides.
const SETTLE: u8 = 45;

/// The setting of the system that has a window open behind the others,
/// never activated: for a run that is only pictured.
pub const BEHIND: &str = "APPKIT_BEHIND";

/// Open a stage in a window, in its app's theme, with these assets, and
/// run until the window is closed.
pub fn run(stage: PStage, asset: impl PAsset + Send + Sync + 'static) {
    let look = Rc::clone(stage.theme());
    let face = look.word(FILE).and_then(|path| asset.load(path));
    let film = asset.film();
    // A window with a caption has no bar of the system's, where the
    // caption can do all that bar does: on Windows.
    let bare = cfg!(target_os = "windows") && PCaption::high(look.as_ref()) > 0.0;
    let stage = stage.bare(bare).lively();
    let launch = move |cx: &mut App| {
        // A family the text system does not know is drawn in a fallback
        // face, so its file is registered before the window opens.
        let added = face.map(|bytes| cx.text_system().add_fonts(vec![Cow::Owned(bytes)]));
        added.and_then(Result::err).into_iter().for_each(|error| warn(&format!("the typeface could not be registered: {error:#}")));
        let bounds = Bounds::centered(None, size(px(look.size(WIDTH).unwrap_or_default()), px(look.size(HEIGHT).unwrap_or_default())), cx);
        let titlebar = TitlebarOptions { title: Some(stage.window.title.clone().into()), appears_transparent: bare, ..Default::default() };
        // The window stays hidden until its first frame is drawn: shown at
        // once, it stood on the screen while that frame was made, answering
        // nothing, and Windows put a "not responding" ghost in its place,
        // behind the window that started it, whose X did nothing.
        // A run that is only pictured (`APPKIT_BEHIND` in its environment)
        // opens behind what the person is working in and never takes the
        // keys from them: shown at once, not activated.
        let behind = std::env::var_os(BEHIND).is_some();
        let option = WindowOptions { window_bounds: Some(WindowBounds::Windowed(bounds)), titlebar: Some(titlebar), show: behind, focus: !behind, ..Default::default() };
        let opened = cx.open_window(option, move |window, cx| {
            cx.new(|cx| {
                let focus = cx.focus_handle();
                window.focus(&focus, cx);
                // Shown, and brought to the front, once the first frame is
                // drawn (the platform runs this after the window is built).
                match behind {
                    true => {}
                    false => window.activate_window(),
                }
                PScreen { stage, focus, glass: None, album: album::Album::of(film), resting: false, keyboard: false, pressed: None, front: false, caret: false, foot: 0.0, settle: 0, gauge: gauge::Gauge::default(), gesture: false }
            })
        });
        // With no window there is nothing to run: say why, the whole of it,
        // and stop.
        match opened {
            Ok(_) if behind => {}
            Ok(_) => cx.activate(true),
            Err(error) => {
                warn(&format!("the window could not be opened: {error:#}"));
                cx.quit();
            }
        }
    };
    // At a desk `run` stays in the system's loop until the app is quit.
    #[cfg(not(target_family = "wasm"))]
    gpui_platform::application().with_assets(source::Source(asset)).run(launch);
    // In a browser the loop is the page's: launching returns at once, and
    // the app lives as long as its handle is kept, which is as long as the
    // page. Dropped, the app and its canvas would go with it. There is one
    // thread there, so the platform is the single-threaded one.
    #[cfg(target_family = "wasm")]
    KEPT.with(|kept| *kept.borrow_mut() = Some(gpui_platform::single_threaded_web().with_assets(source::Source(asset)).run_embedded(launch)));
}

#[cfg(target_family = "wasm")]
thread_local! {
    /// The app running in the page.
    static KEPT: std::cell::RefCell<Option<gpui::ApplicationHandle>> = const { std::cell::RefCell::new(None) };
}
