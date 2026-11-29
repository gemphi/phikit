//! An address opened in the phone's own browser, or the app that takes
//! it: Android's `ACTION_VIEW` intent on the address, started as a task
//! of its own, since the app's thread is not the activity's.

use android_activity::AndroidApp;
use jni::objects::{JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// What the intent asks for: to view what it names.
const VIEW: &str = "android.intent.action.VIEW";
/// `Intent.FLAG_ACTIVITY_NEW_TASK`.
const NEW_TASK: i32 = 0x1000_0000;

/// Open the address.
pub fn open(app: &AndroidApp, address: &str) {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let opened = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let address = JString::new(env, address)?;
        let uri = env.call_static_method(jni_str!("android/net/Uri"), jni_str!("parse"), jni_sig!("(Ljava/lang/String;)Landroid/net/Uri;"), &[JValue::Object(&address)])?.l()?;
        let action = JString::new(env, VIEW)?;
        let intent = env.new_object(jni_str!("android/content/Intent"), jni_sig!("(Ljava/lang/String;Landroid/net/Uri;)V"), &[JValue::Object(&action), JValue::Object(&uri)])?;
        env.call_method(&intent, jni_str!("addFlags"), jni_sig!("(I)Landroid/content/Intent;"), &[JValue::Int(NEW_TASK)])?;
        env.call_method(&activity, jni_str!("startActivity"), jni_sig!("(Landroid/content/Intent;)V"), &[JValue::Object(&intent)])?;
        Ok(())
    });
    opened.err().into_iter().for_each(|error| log::warn!("the address could not be opened: {error:?}"));
}
