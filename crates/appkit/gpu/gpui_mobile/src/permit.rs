//! Android 8 to 10 let an app write into the shared Download folder only
//! once the person has granted it `WRITE_EXTERNAL_STORAGE` (the manifest
//! names it up to Android 10); Android 11 and later let an app put its
//! own files there with nothing granted. Until it is granted, a copy goes
//! to the app's own folder of the shared storage, which needs nothing,
//! and the system asks the person once, for the copies after.

use android_activity::AndroidApp;
use jni::objects::{JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// The permission, by Android's name.
const WRITE: &str = "android.permission.WRITE_EXTERNAL_STORAGE";
/// The newest Android that asks for it: 10.
const ASKS_UNTIL: i32 = 29;
/// What Android answers for a permission granted.
const GRANTED: i32 = 0;
/// The number the answer would come back with; no one listens for it.
const ASKED: i32 = 1;

/// Whether the app may write into the shared Download folder.
pub fn granted(app: &AndroidApp) -> bool {
    match app.config().sdk_version() > ASKS_UNTIL {
        true => true,
        false => check(app).inspect_err(|error| log::warn!("the storage permission could not be read: {error:?}")).unwrap_or(false),
    }
}

/// Have the system ask the person for it (a dialog of its own, once).
pub fn ask(app: &AndroidApp) {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let asked = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let name = JString::new(env, WRITE)?;
        let names = env.new_object_array(1, jni_str!("java/lang/String"), &name)?;
        env.call_method(&activity, jni_str!("requestPermissions"), jni_sig!("([Ljava/lang/String;I)V"), &[JValue::Object(&names), JValue::Int(ASKED)])?;
        Ok(())
    });
    asked.err().into_iter().for_each(|error| log::warn!("the storage permission could not be asked for: {error:?}"));
}

fn check(app: &AndroidApp) -> jni::errors::Result<bool> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    vm.attach_current_thread(|env| -> jni::errors::Result<bool> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let name = JString::new(env, WRITE)?;
        let said = env.call_method(&activity, jni_str!("checkSelfPermission"), jni_sig!("(Ljava/lang/String;)I"), &[JValue::Object(&name)])?.i()?;
        Ok(said == GRANTED)
    })
}
