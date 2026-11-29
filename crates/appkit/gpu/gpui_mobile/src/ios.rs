﻿//! iOS's host. `run` hands the main thread to UIKit (`UIApplicationMain`),
//! which never gives it back. Once the app has launched, a window holds
//! one view whose layer is Metal's (`PhiView`); wgpu draws on it, its
//! touches and the on-screen keyboard's letters go to the window shown,
//! and the screen's display link asks for each frame. The main thread's
//! queue is woken through the main dispatch queue.

use std::cell::RefCell;
use std::ffi::c_void;
use std::path::PathBuf;
use std::ptr::NonNull;
use std::sync::Arc;

use gpui::{DevicePixels, Size, px};
use objc2::rc::Retained;
use objc2::runtime::{AnyClass, AnyObject, NSObject, NSObjectProtocol};
use objc2::{ClassType, MainThreadMarker, MainThreadOnly, define_class, msg_send, sel};
use objc2_foundation::{NSRunLoop, NSSet, NSString};
use objc2_quartz_core::{CADisplayLink, CAMetalLayer};
use objc2_ui_kit::{UIApplication, UIApplicationDelegate, UIEvent, UIKeyInput, UIPasteboard, UIResponder, UIScreen, UITextInputTraits, UITouch, UIView, UIViewController, UIWindow};
use raw_window_handle::{RawDisplayHandle, RawWindowHandle, UiKitDisplayHandle, UiKitWindowHandle};

use crate::dispatcher::Wake;
use crate::host::{Ground, Host, Surface};
use crate::touch::Phase;

/// Where iOS keeps its fonts.
const FONTS: &str = "/System/Library/Fonts";

/// What the main thread keeps while UIKit runs it.
#[derive(Default)]
struct Kept {
    ground: Option<Ground>,
    launch: Option<Box<dyn FnOnce()>>,
    window: Option<Retained<UIWindow>>,
    view: Option<Retained<PhiView>>,
    link: Option<Retained<CADisplayLink>>,
}

thread_local! {
    static KEPT: RefCell<Kept> = RefCell::default();
}

unsafe extern "C" {
    /// The main dispatch queue: what `dispatch_get_main_queue()` is.
    static _dispatch_main_q: c_void;
    fn dispatch_async_f(queue: *const c_void, context: *mut c_void, work: extern "C" fn(*mut c_void));
}

/// Run the main thread's queue: what the wake asks for.
extern "C" fn drain(_: *mut c_void) {
    let ground = KEPT.with(|kept| kept.borrow().ground.clone());
    ground.into_iter().for_each(|ground| _ = ground.dispatcher.drain());
}

fn ground() -> Option<Ground> {
    KEPT.with(|kept| kept.borrow().ground.clone())
}

/// The window shown, for an event to go to.
fn shown() -> Option<std::rc::Rc<crate::shown::Shown>> {
    ground().and_then(|ground| ground.shown())
}

define_class!(
    /// The view gpui draws on: its layer is a Metal layer.
    #[unsafe(super(UIView, UIResponder, NSObject))]
    #[thread_kind = MainThreadOnly]
    #[name = "PhiView"]
    struct PhiView;

    impl PhiView {
        #[unsafe(method(layerClass))]
        fn layer_class() -> &'static AnyClass {
            CAMetalLayer::class()
        }

        #[unsafe(method(layoutSubviews))]
        fn layout_subviews(&self) {
            let _: () = unsafe { msg_send![super(self), layoutSubviews] };
            let (size, scale) = measure(self);
            shown().into_iter().for_each(|shown| shown.resized(size, scale));
        }

        #[unsafe(method(touchesBegan:withEvent:))]
        fn touches_began(&self, touches: &NSSet<UITouch>, _event: Option<&UIEvent>) {
            self.feel(touches, Phase::Down);
        }

        #[unsafe(method(touchesMoved:withEvent:))]
        fn touches_moved(&self, touches: &NSSet<UITouch>, _event: Option<&UIEvent>) {
            self.feel(touches, Phase::Move);
        }

        #[unsafe(method(touchesEnded:withEvent:))]
        fn touches_ended(&self, touches: &NSSet<UITouch>, _event: Option<&UIEvent>) {
            self.feel(touches, Phase::Up);
        }

        #[unsafe(method(touchesCancelled:withEvent:))]
        fn touches_cancelled(&self, touches: &NSSet<UITouch>, _event: Option<&UIEvent>) {
            self.feel(touches, Phase::Cancel);
        }

        #[unsafe(method(canBecomeFirstResponder))]
        fn can_become_first_responder(&self) -> bool {
            true
        }

        /// The display link's tick: the queue, then a frame.
        #[unsafe(method(step:))]
        fn step(&self, _link: &CADisplayLink) {
            ground().into_iter().for_each(|ground| {
                ground.dispatcher.drain();
                ground.shown().into_iter().for_each(|shown| shown.frame());
            });
        }
    }

    unsafe impl NSObjectProtocol for PhiView {}

    unsafe impl UITextInputTraits for PhiView {}

    /// The on-screen keyboard: each letter typed, and the key that rubs out.
    unsafe impl UIKeyInput for PhiView {
        #[unsafe(method(hasText))]
        fn has_text(&self) -> bool {
            true
        }

        #[unsafe(method(insertText:))]
        fn insert_text(&self, text: &NSString) {
            let text = text.to_string();
            shown().into_iter().for_each(|shown| {
                text.chars().for_each(|letter| match letter {
                    '\n' => shown.key("enter", None),
                    letter => shown.key(&letter.to_string(), Some(letter.to_string())),
                });
            });
        }

        #[unsafe(method(deleteBackward))]
        fn delete_backward(&self) {
            shown().into_iter().for_each(|shown| shown.key("backspace", None));
        }
    }
);

impl PhiView {
    fn feel(&self, touches: &NSSet<UITouch>, phase: Phase) {
        let Some(shown) = shown() else { return };
        touches.iter().for_each(|touch| {
            let at = touch.locationInView(Some(&**self));
            shown.feel(Retained::as_ptr(&touch) as u64, phase, gpui::Point { x: px(at.x as f32), y: px(at.y as f32) }, std::time::Instant::now());
        });
    }
}

/// How many pixels the view has, and how many pixels a point is.
fn measure(view: &UIView) -> (Size<DevicePixels>, f32) {
    let (bounds, scale) = (view.bounds(), view.contentScaleFactor());
    (Size { width: DevicePixels((bounds.size.width * scale) as i32), height: DevicePixels((bounds.size.height * scale) as i32) }, scale as f32)
}

define_class!(
    /// What UIKit tells the app as it starts.
    #[unsafe(super(UIResponder, NSObject))]
    #[thread_kind = MainThreadOnly]
    #[name = "PhiDelegate"]
    struct PhiDelegate;

    unsafe impl NSObjectProtocol for PhiDelegate {}

    unsafe impl UIApplicationDelegate for PhiDelegate {
        #[unsafe(method(application:didFinishLaunchingWithOptions:))]
        fn launched(&self, _application: &UIApplication, _options: Option<&AnyObject>) -> bool {
            launch(self.mtm());
            true
        }
    }
);

/// A window filling the screen, its view, the display link; then gpui.
/// The app has no scenes yet, so its window is made on the main screen
/// the way an app without them makes it (TODO.md, window).
#[allow(deprecated)]
fn launch(mtm: MainThreadMarker) {
    let screen = UIScreen::mainScreen(mtm);
    let frame = screen.bounds();
    let window = UIWindow::initWithFrame(UIWindow::alloc(mtm), frame);
    let view: Retained<PhiView> = unsafe { msg_send![PhiView::alloc(mtm), initWithFrame: frame] };
    view.setContentScaleFactor(screen.scale());
    // Two fingers are a pinch (touch.rs): UIKit sends a view one only unless told.
    view.setMultipleTouchEnabled(true);
    let controller = UIViewController::new(mtm);
    controller.setView(Some(&view));
    window.setRootViewController(Some(&controller));
    window.makeKeyAndVisible();
    let link = unsafe { CADisplayLink::displayLinkWithTarget_selector(&view, sel!(step:)) };
    let common = NSString::from_str("kCFRunLoopCommonModes");
    let _: () = unsafe { msg_send![&*link, addToRunLoop: &*NSRunLoop::mainRunLoop(), forMode: &*common] };
    let launch = KEPT.with(|kept| {
        let mut kept = kept.borrow_mut();
        (kept.window, kept.view, kept.link) = (Some(window), Some(view), Some(link));
        kept.launch.take()
    });
    launch.into_iter().for_each(|launch| launch());
}

#[derive(Default)]
pub struct IosHost;

impl IosHost {
    pub fn new() -> Self {
        Self
    }

    fn view() -> Option<Retained<PhiView>> {
        KEPT.with(|kept| kept.borrow().view.clone())
    }
}

impl Host for IosHost {
    fn wake(&self) -> Wake {
        Arc::new(|| unsafe { dispatch_async_f(&raw const _dispatch_main_q, std::ptr::null_mut(), drain) })
    }

    fn run(&self, ground: Ground, launch: Box<dyn FnOnce()>) {
        KEPT.with(|kept| {
            let mut kept = kept.borrow_mut();
            (kept.ground, kept.launch) = (Some(ground), Some(launch));
        });
        let mtm = MainThreadMarker::new().expect("gpui runs on iOS's main thread");
        let delegate = NSString::from_class(PhiDelegate::class());
        UIApplication::main(None, Some(&delegate), mtm);
    }

    fn surface(&self) -> Option<(Surface, f32)> {
        let view = Self::view()?;
        let (size, scale) = measure(&view);
        let window = UiKitWindowHandle::new(NonNull::from(&*view).cast());
        Some((Surface { window: RawWindowHandle::UiKit(window), display: RawDisplayHandle::UiKit(UiKitDisplayHandle::new()), size }, scale))
    }

    fn dark(&self) -> bool {
        // UIUserInterfaceStyleDark is 2.
        let style: isize = Self::view().map_or(0, |view| unsafe {
            let traits: Retained<AnyObject> = msg_send![&*view, traitCollection];
            msg_send![&*traits, userInterfaceStyle]
        });
        style == 2
    }

    fn pasted(&self) -> Option<String> {
        unsafe { UIPasteboard::generalPasteboard().string() }.map(|text| text.to_string())
    }

    fn copy(&self, text: &str) {
        unsafe { UIPasteboard::generalPasteboard().setString(Some(&NSString::from_str(text))) };
    }

    fn keyboard(&self, shown: bool) {
        Self::view().into_iter().for_each(|view| match shown {
            true => _ = view.becomeFirstResponder(),
            false => _ = view.resignFirstResponder(),
        });
    }

    fn folder(&self) -> Option<PathBuf> {
        std::env::var_os("HOME").map(|home| PathBuf::from(home).join("Library").join("Application Support"))
    }

    fn fonts(&self) -> Vec<PathBuf> {
        vec![PathBuf::from(FONTS)]
    }

    /// The app's Documents, which the Files app shows under the app's
    /// name (`UIFileSharingEnabled` in its Info.plist).
    fn kept(&self) -> Option<PathBuf> {
        std::env::var_os("HOME").map(|home| PathBuf::from(home).join("Documents"))
    }
}
