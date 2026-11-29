//! How far down the screen Android keeps for itself: a camera's cutout.
//! The app's window is laid into it (its theme's
//! `windowLayoutInDisplayCutoutMode`, phiogy `android/res`), so its
//! ground fills the whole screen with no black band over it, and what it
//! shows is laid under this (appkit `PFrame::lowered`).

use std::sync::atomic::{AtomicI32, Ordering};

use android_activity::AndroidApp;
use jni::objects::JObject;
use jni::{jni_sig, jni_str};

/// The inset once read: none read yet below nothing.
static TOP: AtomicI32 = AtomicI32::new(-1);

/// How many pixels at the top of the screen the system keeps: the
/// cutout's safe inset. Nothing until the window's insets are known, and
/// nothing on a phone with no cutout or older than Android 9.
pub fn top(app: &AndroidApp) -> f32 {
    let known = TOP.load(Ordering::Relaxed);
    match known >= 0 {
        true => known as f32,
        false => {
            let read = ask(app);
            read.filter(|read| *read >= 0).into_iter().for_each(|read| TOP.store(read, Ordering::Relaxed));
            read.unwrap_or(0).max(0) as f32
        }
    }
}

/// Ask the activity's window: its root insets, their cutout, its safe
/// top. Below nothing while the window has no insets yet.
fn ask(app: &AndroidApp) -> Option<i32> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let asked = vm.attach_current_thread(|env| -> jni::errors::Result<i32> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let window = env.call_method(&activity, jni_str!("getWindow"), jni_sig!("()Landroid/view/Window;"), &[])?.l()?;
        let decor = env.call_method(&window, jni_str!("getDecorView"), jni_sig!("()Landroid/view/View;"), &[])?.l()?;
        let insets = env.call_method(&decor, jni_str!("getRootWindowInsets"), jni_sig!("()Landroid/view/WindowInsets;"), &[])?.l()?;
        if insets.is_null() {
            return Ok(-1);
        }
        let cutout = env.call_method(&insets, jni_str!("getDisplayCutout"), jni_sig!("()Landroid/view/DisplayCutout;"), &[])?.l()?;
        if cutout.is_null() {
            return Ok(0);
        }
        env.call_method(&cutout, jni_str!("getSafeInsetTop"), jni_sig!("()I"), &[])?.i()
    });
    asked.inspect_err(|error| log::warn!("the screen's cutout could not be read: {error:?}")).ok()
}
