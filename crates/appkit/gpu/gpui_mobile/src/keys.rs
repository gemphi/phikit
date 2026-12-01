//! The on-screen keyboard: shown while a field takes the keys, put away when none does. The app's activity has a
//! view of its own the keyboard writes into (phiogy `android/java`, `PhiogyActivity.keyboard`), which hands every
//! letter on as a key; an activity without one (a plain NativeActivity) is asked through the NDK, where a keyboard's
//! words after their first letter do not arrive.

use android_activity::AndroidApp;
use jni::objects::JObject;
use jni::{JValue, jni_sig, jni_str};

/// Show the keyboard, or put it away.
pub fn keyboard(app: &AndroidApp, shown: bool) {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let asked = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        env.call_method(&activity, jni_str!("keyboard"), jni_sig!("(Z)V"), &[JValue::Bool(shown.into())])?;
        Ok(())
    });
    match (asked, shown) {
        (Ok(()), _) => {}
        (Err(_), true) => app.show_soft_input(false),
        (Err(_), false) => app.hide_soft_input(false),
    }
}
