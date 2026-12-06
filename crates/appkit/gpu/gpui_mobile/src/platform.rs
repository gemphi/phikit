//! gpui's platform on a phone: one window that fills the screen, drawn
//! through gpui's wgpu renderer, its work on the dispatcher, and what
//! only the system can do handed to the host (`host.rs`). The same for
//! Android and iOS; most of what a desk offers (menus, a dock, file
//! dialogs, a cursor) is nothing here.

use std::cell::RefCell;
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::sync::Arc;

use anyhow::{Result, anyhow};
use futures::channel::oneshot;
use gpui::{Action, AnyWindowHandle, BackgroundExecutor, ClipboardItem, CursorStyle, DummyKeyboardMapper, ForegroundExecutor, Keymap, Menu, MenuItem, PathPromptOptions, Platform, PlatformDisplay, PlatformKeyboardLayout, PlatformKeyboardMapper, PlatformTextSystem, PlatformWindow, Task, ThermalState, WindowAppearance, WindowParams};
use gpui_wgpu::GpuContext;

use crate::dispatcher::MobileDispatcher;
use crate::display::MobileDisplay;
use crate::host::{Ground, Host};
use crate::shown::Shown;
use crate::window::MobileWindow;

/// The keyboard as gpui names it: the system's own, which the app never
/// lays out itself.
pub struct MobileKeyboardLayout;

impl PlatformKeyboardLayout for MobileKeyboardLayout {
    fn id(&self) -> &str {
        "system"
    }

    fn name(&self) -> &str {
        "System"
    }
}

pub struct MobilePlatform {
    host: Rc<dyn Host>,
    dispatcher: Arc<MobileDispatcher>,
    background: BackgroundExecutor,
    foreground: ForegroundExecutor,
    text: Arc<dyn PlatformTextSystem>,
    display: Rc<MobileDisplay>,
    context: GpuContext,
    shown: Rc<RefCell<Option<Rc<Shown>>>>,
    quit: RefCell<Option<Box<dyn FnMut()>>>,
}

impl MobilePlatform {
    /// The platform on this host. `face` is the system's own typeface,
    /// for text in a family the app did not bring.
    pub fn new(host: Rc<dyn Host>, face: &str) -> Self {
        let dispatcher = Arc::new(MobileDispatcher::new(host.wake()));
        let (background, foreground) = (BackgroundExecutor::new(dispatcher.clone()), ForegroundExecutor::new(dispatcher.clone()));
        let cosmic = gpui_wgpu::CosmicTextSystem::new(face);
        // The phone's own fonts, for the letters the app's font lacks.
        host.fonts().iter().for_each(|folder| cosmic.load_fonts_dir(folder));
        let text: Arc<dyn PlatformTextSystem> = Arc::new(cosmic);
        let display = Rc::new(MobileDisplay::new(Default::default()));
        Self { host, dispatcher, background, foreground, text, display, context: Rc::new(RefCell::new(None)), shown: Rc::default(), quit: RefCell::new(None) }
    }
}

impl Platform for MobilePlatform {
    fn background_executor(&self) -> BackgroundExecutor {
        self.background.clone()
    }

    fn foreground_executor(&self) -> ForegroundExecutor {
        self.foreground.clone()
    }

    fn text_system(&self) -> Arc<dyn PlatformTextSystem> {
        self.text.clone()
    }

    fn run(&self, on_finish_launching: Box<dyn 'static + FnOnce()>) {
        let ground = Ground { dispatcher: self.dispatcher.clone(), shown: self.shown.clone() };
        self.host.run(ground, on_finish_launching);
        // The system ended the app: the host ends it here, before gpui lets the app go. (gpui's own quit is not run:
        // it waits on the main thread's queue while it holds the app, and what waits there then finds it held.)
        self.host.end();
    }

    fn quit(&self) {
        let quit = self.quit.borrow_mut().take();
        quit.into_iter().for_each(|mut quit| quit());
        self.host.quit();
    }

    fn restart(&self, _binary_path: Option<PathBuf>) {}

    fn activate(&self, _ignoring_other_apps: bool) {}

    fn hide(&self) {}

    fn hide_other_apps(&self) {}

    fn unhide_other_apps(&self) {}

    fn displays(&self) -> Vec<Rc<dyn PlatformDisplay>> {
        vec![self.display.clone()]
    }

    fn primary_display(&self) -> Option<Rc<dyn PlatformDisplay>> {
        Some(self.display.clone())
    }

    fn active_window(&self) -> Option<AnyWindowHandle> {
        None
    }

    /// The one window, on the surface the system gave. A phone shows one
    /// window at a time: a second, while the first is open, is refused.
    fn open_window(&self, _handle: AnyWindowHandle, _params: WindowParams) -> Result<Box<dyn PlatformWindow>> {
        if self.shown.borrow().is_some() {
            return Err(anyhow!("a phone shows one window at a time"));
        }
        let (surface, scale) = self.host.surface().ok_or_else(|| anyhow!("the system has given no surface to draw on yet"))?;
        let shown = Rc::new(Shown::new(self.context.clone(), surface, scale)?);
        self.display.set(shown.state.borrow().size);
        *self.shown.borrow_mut() = Some(shown.clone());
        Ok(Box::new(MobileWindow { shown, display: self.display.clone(), host: self.host.clone(), slot: self.shown.clone() }))
    }

    fn window_appearance(&self) -> WindowAppearance {
        match self.host.dark() {
            true => WindowAppearance::Dark,
            false => WindowAppearance::Light,
        }
    }

    fn open_url(&self, url: &str) {
        self.host.open_url(url);
    }

    fn on_open_urls(&self, _callback: Box<dyn FnMut(Vec<String>)>) {}

    fn register_url_scheme(&self, _url: &str) -> Task<Result<()>> {
        Task::ready(Ok(()))
    }

    /// A phone has no disk to look through: the host shows the system's
    /// picker, several at once where several are asked for, and the
    /// files chosen are answered by the paths of their copies.
    fn prompt_for_paths(&self, options: PathPromptOptions) -> oneshot::Receiver<Result<Option<Vec<PathBuf>>>> {
        let (sender, receiver) = oneshot::channel();
        self.host.choose(options.multiple, sender);
        receiver
    }

    /// A phone asks nowhere: the file goes where the phone keeps what
    /// was downloaded, under its own name, numbered when that is taken.
    fn prompt_for_new_path(&self, _directory: &Path, suggested_name: Option<&str>) -> oneshot::Receiver<Result<Option<PathBuf>>> {
        let (sender, receiver) = oneshot::channel();
        let kept = suggested_name.zip(self.host.kept()).map(|(name, folder)| std::fs::create_dir_all(&folder).map(|()| crate::kept::free(&folder, name)));
        _ = sender.send(kept.transpose().map_err(anyhow::Error::from));
        receiver
    }

    fn can_select_mixed_files_and_dirs(&self) -> bool {
        false
    }

    fn reveal_path(&self, _path: &Path) {}

    fn open_with_system(&self, _path: &Path) {}

    fn on_quit(&self, callback: Box<dyn FnMut()>) {
        *self.quit.borrow_mut() = Some(callback);
    }

    fn on_reopen(&self, _callback: Box<dyn FnMut()>) {}

    fn on_system_wake(&self, _callback: Box<dyn FnMut()>) {}

    fn set_menus(&self, _menus: Vec<Menu>, _keymap: &Keymap) {}

    fn set_dock_menu(&self, _menu: Vec<MenuItem>, _keymap: &Keymap) {}

    fn on_app_menu_action(&self, _callback: Box<dyn FnMut(&dyn Action)>) {}

    fn on_will_open_app_menu(&self, _callback: Box<dyn FnMut()>) {}

    fn on_validate_app_menu_command(&self, _callback: Box<dyn FnMut(&dyn Action) -> bool>) {}

    fn thermal_state(&self) -> ThermalState {
        ThermalState::Nominal
    }

    fn on_thermal_state_change(&self, _callback: Box<dyn FnMut()>) {}

    fn compositor_name(&self) -> &'static str {
        "Mobile"
    }

    fn app_path(&self) -> Result<PathBuf> {
        self.host.folder().ok_or_else(|| anyhow!("the app has no folder on this phone"))
    }

    fn path_for_auxiliary_executable(&self, _name: &str) -> Result<PathBuf> {
        Err(anyhow!("a phone runs no other programs"))
    }

    fn set_cursor_style(&self, _style: CursorStyle) {}

    fn hide_cursor_until_mouse_moves(&self) {}

    fn is_cursor_visible(&self) -> bool {
        false
    }

    fn should_auto_hide_scrollbars(&self) -> bool {
        true
    }

    fn read_from_clipboard(&self) -> Option<ClipboardItem> {
        self.host.pasted().map(ClipboardItem::new_string)
    }

    fn write_to_clipboard(&self, item: ClipboardItem) {
        item.text().into_iter().for_each(|text| self.host.copy(&text));
    }

    fn write_credentials(&self, _url: &str, _username: &str, _password: &[u8]) -> Task<Result<()>> {
        Task::ready(Err(anyhow!("this phone keeps no credentials for the app yet")))
    }

    fn read_credentials(&self, _url: &str) -> Task<Result<Option<(String, Vec<u8>)>>> {
        Task::ready(Ok(None))
    }

    fn delete_credentials(&self, _url: &str) -> Task<Result<()>> {
        Task::ready(Ok(()))
    }

    fn keyboard_layout(&self) -> Box<dyn PlatformKeyboardLayout> {
        Box::new(MobileKeyboardLayout)
    }

    fn keyboard_mapper(&self) -> Rc<dyn PlatformKeyboardMapper> {
        Rc::new(DummyKeyboardMapper)
    }

    fn on_keyboard_layout_change(&self, _callback: Box<dyn FnMut()>) {}
}
