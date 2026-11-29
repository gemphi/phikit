//! A file the app kept where the person's files are (the Download
//! folder, `kept.rs`) is told to Android's media index, which the Files
//! app and every other app list them from. A file written by its path
//! is found by the index only when the phone next looks, which may be
//! long after; `MediaScannerConnection.scanFile` has it looked at now.

use std::path::Path;

use android_activity::AndroidApp;
use jni::objects::{JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// Have Android's media index take in the file at that path.
pub fn scan(app: &AndroidApp, path: &Path) {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let told = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let context = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let path = JString::new(env, path.to_string_lossy())?;
        let paths = env.new_object_array(1, jni_str!("java/lang/String"), &path)?;
        // No kinds named (the index reads them from the endings), and no
        // one to tell when it is done.
        let none = JObject::null();
        env.call_static_method(
            jni_str!("android/media/MediaScannerConnection"),
            jni_str!("scanFile"),
            jni_sig!("(Landroid/content/Context;[Ljava/lang/String;[Ljava/lang/String;Landroid/media/MediaScannerConnection$OnScanCompletedListener;)V"),
            &[JValue::Object(&context), JValue::Object(&paths), JValue::Object(&none), JValue::Object(&none)],
        )?;
        Ok(())
    });
    told.err().into_iter().for_each(|error| log::warn!("the phone's media index was not told of a kept file: {error:?}"));
}
