//! How much of the screen Android keeps for itself: at the top a camera's
//! cutout, at the foot the bar its navigation or gestures are made on.
//! The app's window is laid under both (its theme's
//! `windowLayoutInDisplayCutoutMode`, phiogy `android/res`), so its
//! ground fills the whole screen with no black band, and what it shows is
//! laid between them (appkit `PStage::inset`).

use std::sync::atomic::{AtomicI32, Ordering};

use android_activity::AndroidApp;
use jni::objects::JObject;
use jni::{jni_sig, jni_str};

/// The insets once read, the top's and the foot's: none read yet below nothing.
static TOP: AtomicI32 = AtomicI32::new(-1);
static FOOT: AtomicI32 = AtomicI32::new(-1);

/// How many pixels at the top and at the foot of the screen the system
/// keeps. Nothing until the window's insets are known; at the top
/// nothing on a phone with no cutout or older than Android 9.
pub fn kept(app: &AndroidApp) -> (f32, f32) {
    let known = (TOP.load(Ordering::Relaxed), FOOT.load(Ordering::Relaxed));
    let (top, foot) = match known.0 >= 0 && known.1 >= 0 {
        true => (known.0 as f32, known.1 as f32),
        false => {
            let read = ask(app).filter(|(top, foot)| *top >= 0 && *foot >= 0);
            read.into_iter().for_each(|(top, foot)| {
                TOP.store(top, Ordering::Relaxed);
                FOOT.store(foot, Ordering::Relaxed);
            });
            read.map_or((0.0, 0.0), |(top, foot)| (top as f32, foot as f32))
        }
    };
    (top, foot.max(keyboard(app)))
}

/// How much of the window's foot the on-screen keyboard covers, while it
/// is shown: a NativeActivity's window is not made smaller for it, but
/// its content rectangle ends over it.
fn keyboard(app: &AndroidApp) -> f32 {
    let tall = app.native_window().map_or(0, |window| window.height());
    let seen = app.content_rect();
    // A rectangle not told yet is empty: nothing is known to cover the window then.
    match seen.bottom > seen.top {
        true => (tall - seen.bottom).max(0) as f32,
        false => 0.0,
    }
}

/// Ask the activity's window: its root insets; their cutout's safe top,
/// and the foot the system's bars keep whether shown or not (the stable
/// inset: the keyboard is not in it). Below nothing while the window has
/// no insets yet.
fn ask(app: &AndroidApp) -> Option<(i32, i32)> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let asked = vm.attach_current_thread(|env| -> jni::errors::Result<(i32, i32)> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let window = env.call_method(&activity, jni_str!("getWindow"), jni_sig!("()Landroid/view/Window;"), &[])?.l()?;
        let decor = env.call_method(&window, jni_str!("getDecorView"), jni_sig!("()Landroid/view/View;"), &[])?.l()?;
        let insets = env.call_method(&decor, jni_str!("getRootWindowInsets"), jni_sig!("()Landroid/view/WindowInsets;"), &[])?.l()?;
        if insets.is_null() {
            return Ok((-1, -1));
        }
        let foot = env.call_method(&insets, jni_str!("getStableInsetBottom"), jni_sig!("()I"), &[])?.i()?;
        let cutout = env.call_method(&insets, jni_str!("getDisplayCutout"), jni_sig!("()Landroid/view/DisplayCutout;"), &[])?.l()?;
        if cutout.is_null() {
            return Ok((0, foot));
        }
        Ok((env.call_method(&cutout, jni_str!("getSafeInsetTop"), jni_sig!("()I"), &[])?.i()?, foot))
    });
    asked.inspect_err(|error| log::warn!("the screen's insets could not be read: {error:?}")).ok()
}
