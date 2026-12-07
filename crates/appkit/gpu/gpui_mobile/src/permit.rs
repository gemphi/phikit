//! What the phone must let the app do, asked of Android by a permission's
//! own name (`android.permission.RECORD_AUDIO`): whether the person has
//! granted one, and the system's own dialog that asks them for several at
//! once. Nothing listens for the answer: what needs it looks again the
//! next time it is used. The manifest (`android/AndroidManifest.xml` of
//! the app) must name every permission asked for here, or Android refuses
//! it without asking.
//!
//! One rule of its own: Android 8 to 10 let an app write into the shared
//! Download folder only once the person has granted it
//! `WRITE_EXTERNAL_STORAGE` (the manifest names it up to Android 10);
//! Android 11 and later let an app put its own files there with nothing
//! granted. Until it is granted, a copy goes to the app's own folder of
//! the shared storage, which needs nothing, and the system asks the
//! person once, for the copies after.

use android_activity::AndroidApp;
use jni::objects::{JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// The storage permission, by Android's name.
const WRITE: &str = "android.permission.WRITE_EXTERNAL_STORAGE";
/// The newest Android that asks for it: 10.
const ASKS_UNTIL: i32 = 29;
/// What Android answers for a permission granted.
const GRANTED: i32 = 0;
/// The number the answer would come back with; no one listens for it.
const ASKED: i32 = 1;

/// Whether the app may write into the shared Download folder.
pub fn storage(app: &AndroidApp) -> bool {
    match app.config().sdk_version() > ASKS_UNTIL {
        true => true,
        false => granted(app, WRITE),
    }
}

/// Have the system ask the person for that (a dialog of its own, once).
pub fn ask_storage(app: &AndroidApp) {
    ask(app, &[WRITE]);
}

/// Whether the person has granted the permission of that name; not,
/// where the phone could not be asked.
pub fn granted(app: &AndroidApp, name: &str) -> bool {
    check(app, name).inspect_err(|error| log::warn!("the permission {name} could not be read: {error:?}")).unwrap_or(false)
}

/// Whether the person has given the app leave for each of these. Where
/// one is wanting the system asks them for all that are, in one dialog
/// of its own, and the answer is seen the next time this is asked.
pub fn leave(app: &AndroidApp, names: &[&str]) -> bool {
    let wanting: Vec<&str> = names.iter().copied().filter(|name| !granted(app, name)).collect();
    if !wanting.is_empty() {
        ask(app, &wanting);
    }
    wanting.is_empty()
}

/// Have the system ask the person for these, in one dialog of its own.
pub fn ask(app: &AndroidApp, names: &[&str]) {
    let Some((first, rest)) = names.split_first() else { return };
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let asked = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let name = JString::new(env, first)?;
        let list = env.new_object_array(names.len() as i32, jni_str!("java/lang/String"), &name)?;
        for (index, name) in rest.iter().enumerate() {
            let name = JString::new(env, name)?;
            list.set_element(env, index + 1, &name)?;
        }
        env.call_method(&activity, jni_str!("requestPermissions"), jni_sig!("([Ljava/lang/String;I)V"), &[JValue::Object(&list), JValue::Int(ASKED)])?;
        Ok(())
    });
    asked.err().into_iter().for_each(|error| log::warn!("the permissions {names:?} could not be asked for: {error:?}"));
}

fn check(app: &AndroidApp, name: &str) -> jni::errors::Result<bool> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    vm.attach_current_thread(|env| -> jni::errors::Result<bool> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let name = JString::new(env, name)?;
        let said = env.call_method(&activity, jni_str!("checkSelfPermission"), jni_sig!("(Ljava/lang/String;)I"), &[JValue::Object(&name)])?.i()?;
        Ok(said == GRANTED)
    })
}
