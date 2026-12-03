//! Whether the app may read the person's own files in the phone's shared storage — their pictures
//! and videos, and what anything saved to Download — and asking them for it. Android 11 and later
//! grant it as one standing ("all files access", `MANAGE_EXTERNAL_STORAGE`): asking opens the
//! system's own page for this app, where the person turns it on once. The ones before grant
//! `READ_EXTERNAL_STORAGE` in a dialog of the system's own. Either way the system keeps the
//! answer, and the work sync reads nothing until the person has said yes.

use android_activity::AndroidApp;
use jni::objects::{JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// The one permission the Androids before 11 read the shared storage by.
const BEFORE: &str = "android.permission.READ_EXTERNAL_STORAGE";
/// The first Android that grants it as a standing instead: 11.
const STANDING: i32 = 30;
/// The system page where the person turns the standing on for this app.
const PAGE: &str = "android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION";
/// What Android answers for a permission granted.
const GRANTED: i32 = 0;
/// The number a dialog's answer would come back under; the next look reads it instead.
const ASKED: i32 = 2;

/// Whether the person has let the app read the shared storage.
pub fn granted(app: &AndroidApp) -> bool {
    let said = match app.config().sdk_version() >= STANDING {
        true => standing(app),
        false => check(app),
    };
    said.inspect_err(|error| log::warn!("the storage permission could not be read: {error:?}")).unwrap_or(false)
}

/// Have the system ask the person for it: its page for the standing, its dialog before Android 11.
/// It keeps the answer; the next look reads it.
pub fn ask(app: &AndroidApp) {
    let asked = match app.config().sdk_version() >= STANDING {
        true => page(app),
        false => dialog(app),
    };
    asked.err().into_iter().for_each(|error| log::warn!("the storage permission could not be asked for: {error:?}"));
}

/// Whether the standing is on: `Environment.isExternalStorageManager()`.
fn standing(app: &AndroidApp) -> jni::errors::Result<bool> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    vm.attach_current_thread(|env| {
        env.call_static_method(jni_str!("android/os/Environment"), jni_str!("isExternalStorageManager"), jni_sig!("()Z"), &[])?.z()
    })
}

/// The app's own package name, read from where its files are kept (`/data/user/0/<package>/files`).
fn package(app: &AndroidApp) -> Option<String> {
    let files = app.internal_data_path()?;
    Some(files.parent()?.file_name()?.to_str()?.to_string())
}

/// Open the system's page for the standing, on this app: the person turns it on there and comes back.
fn page(app: &AndroidApp) -> jni::errors::Result<()> {
    let own = package(app).unwrap_or_default();
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    vm.attach_current_thread(|env| {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let at = JString::new(env, format!("package:{own}"))?;
        let this = env.call_static_method(jni_str!("android/net/Uri"), jni_str!("parse"), jni_sig!("(Ljava/lang/String;)Landroid/net/Uri;"), &[JValue::Object(&at)])?.l()?;
        let action = JString::new(env, PAGE)?;
        let intent = env.new_object(jni_str!("android/content/Intent"), jni_sig!("(Ljava/lang/String;Landroid/net/Uri;)V"), &[JValue::Object(&action), JValue::Object(&this)])?;
        env.call_method(&activity, jni_str!("startActivity"), jni_sig!("(Landroid/content/Intent;)V"), &[JValue::Object(&intent)])?;
        Ok(())
    })
}

/// Whether the dialog's permission was granted, before Android 11.
fn check(app: &AndroidApp) -> jni::errors::Result<bool> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    vm.attach_current_thread(|env| {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let name = JString::new(env, BEFORE)?;
        let said = env.call_method(&activity, jni_str!("checkSelfPermission"), jni_sig!("(Ljava/lang/String;)I"), &[JValue::Object(&name)])?.i()?;
        Ok(said == GRANTED)
    })
}

/// Have the system put its dialog, before Android 11.
fn dialog(app: &AndroidApp) -> jni::errors::Result<()> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    vm.attach_current_thread(|env| {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let name = JString::new(env, BEFORE)?;
        let wanted = env.new_object_array(1, jni_str!("java/lang/String"), &name)?;
        env.call_method(&activity, jni_str!("requestPermissions"), jni_sig!("([Ljava/lang/String;I)V"), &[JValue::Object(&wanted), JValue::Int(ASKED)])?;
        Ok(())
    })
}
