//! What was copied, and copying, through Android's own clipboard (the
//! activity's `ClipboardManager`): what another app copied, such as a
//! code from a letter, is pasted into a field, and what the app copies
//! can be pasted anywhere. Text only; whatever else was copied reads as
//! its text, as Android's `coerceToText` gives it.

use android_activity::AndroidApp;
use jni::objects::{JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// The name of the system's service that keeps what was copied.
const SERVICE: &str = "clipboard";
/// The label a copy is kept under, which a person never reads.
const LABEL: &str = "text";

/// What was copied last, as text; nothing when nothing was, or the phone
/// did not say.
pub fn pasted(app: &AndroidApp) -> Option<String> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let read = vm.attach_current_thread(|env| -> jni::errors::Result<Option<String>> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let name = JString::new(env, SERVICE)?;
        let board = env.call_method(&activity, jni_str!("getSystemService"), jni_sig!("(Ljava/lang/String;)Ljava/lang/Object;"), &[JValue::Object(&name)])?.l()?;
        let clip = env.call_method(&board, jni_str!("getPrimaryClip"), jni_sig!("()Landroid/content/ClipData;"), &[])?.l()?;
        if clip.is_null() || env.call_method(&clip, jni_str!("getItemCount"), jni_sig!("()I"), &[])?.i()? < 1 {
            return Ok(None);
        }
        let item = env.call_method(&clip, jni_str!("getItemAt"), jni_sig!("(I)Landroid/content/ClipData$Item;"), &[JValue::Int(0)])?.l()?;
        let text = env.call_method(&item, jni_str!("coerceToText"), jni_sig!("(Landroid/content/Context;)Ljava/lang/CharSequence;"), &[JValue::Object(&activity)])?.l()?;
        if text.is_null() {
            return Ok(None);
        }
        let text = env.call_method(&text, jni_str!("toString"), jni_sig!("()Ljava/lang/String;"), &[])?.l()?;
        env.cast_local::<JString>(text)?.try_to_string(env).map(Some)
    });
    read.unwrap_or_else(|error| {
        log::warn!("what was copied could not be read: {error:?}");
        None
    })
}

/// Keep `text` as what was copied.
pub fn copy(app: &AndroidApp, text: &str) {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let kept = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let name = JString::new(env, SERVICE)?;
        let board = env.call_method(&activity, jni_str!("getSystemService"), jni_sig!("(Ljava/lang/String;)Ljava/lang/Object;"), &[JValue::Object(&name)])?.l()?;
        let (label, words) = (JString::new(env, LABEL)?, JString::new(env, text)?);
        let clip = env.call_static_method(jni_str!("android/content/ClipData"), jni_str!("newPlainText"), jni_sig!("(Ljava/lang/CharSequence;Ljava/lang/CharSequence;)Landroid/content/ClipData;"), &[JValue::Object(&label), JValue::Object(&words)])?.l()?;
        env.call_method(&board, jni_str!("setPrimaryClip"), jni_sig!("(Landroid/content/ClipData;)V"), &[JValue::Object(&clip)])?;
        Ok(())
    });
    kept.err().into_iter().for_each(|error| log::warn!("the text could not be copied: {error:?}"));
}
