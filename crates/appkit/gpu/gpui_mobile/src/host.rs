//! The system's own part, as the shared platform sees it: a host runs
//! the system's loop and does the few things only the system can (open
//! an address, keep a copied text, show the keyboard). Android and iOS
//! each write one; everything else is the same on both.

use std::cell::RefCell;
use std::rc::Rc;
use std::sync::Arc;

use gpui::{DevicePixels, Size};
use raw_window_handle::{DisplayHandle, HandleError, HasDisplayHandle, HasWindowHandle, RawDisplayHandle, RawWindowHandle, WindowHandle};

use crate::dispatcher::{MobileDispatcher, Wake};
use crate::shown::Shown;

/// What the system draws on: its window (Android's `ANativeWindow`, an
/// iOS `UIView` with a Metal layer) and how many pixels it has.
#[derive(Clone, Copy, Debug)]
pub struct Surface {
    pub window: RawWindowHandle,
    pub display: RawDisplayHandle,
    pub size: Size<DevicePixels>,
}

// The handles are pointers the system keeps alive while the surface is
// shown; wgpu asks for Send and Sync to make a surface of them, and they
// are only used on the main thread.
unsafe impl Send for Surface {}
unsafe impl Sync for Surface {}

impl HasWindowHandle for Surface {
    fn window_handle(&self) -> Result<WindowHandle<'_>, HandleError> {
        Ok(unsafe { WindowHandle::borrow_raw(self.window) })
    }
}

impl HasDisplayHandle for Surface {
    fn display_handle(&self) -> Result<DisplayHandle<'_>, HandleError> {
        Ok(unsafe { DisplayHandle::borrow_raw(self.display) })
    }
}

/// What a host's loop works with: the queue it drains when woken, and
/// the window shown, once there is one.
#[derive(Clone)]
pub struct Ground {
    pub dispatcher: Arc<MobileDispatcher>,
    pub shown: Rc<RefCell<Option<Rc<Shown>>>>,
}

impl Ground {
    /// The window shown, for an event to go to.
    pub fn shown(&self) -> Option<Rc<Shown>> {
        self.shown.borrow().clone()
    }
}

/// The system's part.
pub trait Host {
    /// How any thread wakes the main thread's loop.
    fn wake(&self) -> Wake;

    /// Enter the system's loop. `launch` is run once the system can
    /// draw: a window opened before that would have nothing to draw on.
    fn run(&self, ground: Ground, launch: Box<dyn FnOnce()>);

    /// The surface to draw on now, and how many pixels a point is.
    fn surface(&self) -> Option<(Surface, f32)>;

    /// Whether the person has the system dark.
    fn dark(&self) -> bool {
        false
    }

    /// Open an address in the system's browser.
    fn open_url(&self, url: &str) {
        log::warn!("this phone cannot open {url} yet");
    }

    /// What was copied, and copy a text.
    fn pasted(&self) -> Option<String> {
        None
    }
    fn copy(&self, _text: &str) {}

    /// Show the on-screen keyboard, or put it away.
    fn keyboard(&self, _shown: bool) {}

    /// The folders the system keeps its fonts in, which the font database
    /// does not find by itself on a phone.
    fn fonts(&self) -> Vec<std::path::PathBuf> {
        Vec::new()
    }

    /// Where the app may keep its files.
    fn folder(&self) -> Option<std::path::PathBuf> {
        None
    }

    /// Where a file the person keeps goes, with no dialog to ask: the
    /// folder the phone keeps what was downloaded in (`kept.rs`).
    fn kept(&self) -> Option<std::path::PathBuf> {
        None
    }

    /// Have the person choose files, one or `many` (gpui's
    /// `prompt_for_paths`): the system's own picker, and each file chosen
    /// copied into the app's folder (`chosen.rs`), their paths the
    /// answer. A host with no picker answers at once that nothing was
    /// chosen.
    fn choose(&self, _many: bool, answer: crate::chosen::Answer) {
        _ = answer.send(Ok(None));
    }

    /// Leave the app, where the system lets an app do that.
    fn quit(&self) {}

    /// The system ended the app (`run` returned). A host whose system may
    /// start the app again in the same process ends that process here, so it starts afresh: what was running never
    /// meets the app gone from under it.
    fn end(&self) {}
}
