//! Handing a text to another app of the phone: the system's own share
//! sheet (`ACTION_SEND`), with every app that takes a text. A
//! NativeActivity shows it through a few lines of Java of its own
//! (phiogy `android/java`, `Share.offer`), as the picker of files is
//! shown (`pick.rs`); nothing is heard back, since nothing is needed.

use android_activity::AndroidApp;
use jni::objects::{JClass, JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// The Java that shows the sheet, by the name its class is found by.
const CLASS: &str = "com.phiegg.phiogy.Share";

/// Show the share sheet for that text. `false` where it could not be
/// shown, so the app can offer the text another way.
pub fn offer(app: &AndroidApp, text: &str) -> bool {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let shown = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        // The app's own classes are found by the activity's loader: a thread of the app's sees only Android's.
        let loader = env.call_method(&activity, jni_str!("getClassLoader"), jni_sig!("()Ljava/lang/ClassLoader;"), &[])?.l()?;
        let name = JString::new(env, CLASS)?;
        let class = env.call_method(&loader, jni_str!("loadClass"), jni_sig!("(Ljava/lang/String;)Ljava/lang/Class;"), &[JValue::Object(&name)])?.l()?;
        let class = env.cast_local::<JClass>(class)?;
        let text = JString::new(env, text)?;
        env.call_static_method(&class, jni_str!("offer"), jni_sig!("(Landroid/app/Activity;Ljava/lang/String;)V"), &[JValue::Object(&activity), JValue::Object(&text)])?;
        Ok(())
    });
    shown.map_err(|error| log::warn!("the share sheet could not be shown: {error:?}")).is_ok()
}
