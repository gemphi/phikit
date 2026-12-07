//! Android's sheet for sharing: a text (a thing's address on the web)
//! handed to the apps the person shares with (`ACTION_SEND`, through
//! the system's chooser). Nothing comes back: once the sheet is up,
//! what is done with the text is the other app's. A few lines of Java
//! show it (phiogy `android/java`, `Share`), on the window's thread.

use android_activity::AndroidApp;
use jni::objects::{JClass, JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// The Java that shows the sheet, by the name its class is found by.
const CLASS: &str = "com.phiegg.phiogy.Share";

/// Show the sheet with that text. `false` where it could not be shown.
pub fn send(app: &AndroidApp, text: &str) -> bool {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let shown = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let loader = env.call_method(&activity, jni_str!("getClassLoader"), jni_sig!("()Ljava/lang/ClassLoader;"), &[])?.l()?;
        let name = JString::new(env, CLASS)?;
        let class = env.call_method(&loader, jni_str!("loadClass"), jni_sig!("(Ljava/lang/String;)Ljava/lang/Class;"), &[JValue::Object(&name)])?.l()?;
        let class = env.cast_local::<JClass>(class)?;
        let text = JString::new(env, text)?;
        env.call_static_method(&class, jni_str!("send"), jni_sig!("(Landroid/app/Activity;Ljava/lang/String;)V"), &[JValue::Object(&activity), JValue::Object(&text)])?;
        Ok(())
    });
    shown.inspect_err(|error| log::warn!("the sheet for sharing could not be shown: {error:?}")).is_ok()
}
