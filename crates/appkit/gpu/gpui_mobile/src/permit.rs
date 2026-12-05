//! Whether the app may read the person's own photos and videos in the phone's shared storage, and
//! asking them for it — the way a photo app does. Android 13 and later grant it as two runtime
//! permissions (`READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO`): asking puts the system's own dialog in
//! front of the app — "Allow Phiogy to access photos and videos?" — where the person says yes once.
//! The ones before grant `READ_EXTERNAL_STORAGE` in the same kind of dialog. No standing to turn on
//! in the settings, no page to find: the person answers in the app. Either way the system keeps the
//! answer, and the work sync reads nothing until the person has said yes.

use android_activity::AndroidApp;
use jni::objects::{JObject, JString};
use jni::{JValue, jni_sig, jni_str};

/// The two permissions a photo app reads the gallery by, from Android 13.
const IMAGES: &str = "android.permission.READ_MEDIA_IMAGES";
const VIDEO: &str = "android.permission.READ_MEDIA_VIDEO";
/// The one the Androids before 13 read the shared storage by.
const BEFORE: &str = "android.permission.READ_EXTERNAL_STORAGE";
/// The first Android that splits the read into the media permissions: 13.
const MEDIA: i32 = 33;
/// What Android answers for a permission granted.
const GRANTED: i32 = 0;
/// The number a dialog's answer would come back under; the next look reads it instead.
const ASKED: i32 = 2;

/// The permissions this Android reads the person's photos and videos by.
fn wanted(app: &AndroidApp) -> &'static [&'static str] {
    match app.config().sdk_version() >= MEDIA {
        true => &[IMAGES, VIDEO],
        false => &[BEFORE],
    }
}

/// Whether the person has let the app read their photos and videos.
pub fn granted(app: &AndroidApp) -> bool {
    check(app, wanted(app))
        .map(|each| each.iter().all(|&ok| ok))
        .inspect_err(|error| log::warn!("the media permission could not be read: {error:?}"))
        .unwrap_or(false)
}

/// Have the system put its dialog in front of the person — "Allow Phiogy to access photos and
/// videos?" on Android 13 and later, the read dialog before. It keeps the answer; the next look
/// reads it.
pub fn ask(app: &AndroidApp) {
    ask_for(app, wanted(app))
        .err()
        .into_iter()
        .for_each(|error| log::warn!("the media permission could not be asked for: {error:?}"));
}

/// Whether each named permission is granted: `checkSelfPermission` for each.
fn check(app: &AndroidApp, names: &[&str]) -> jni::errors::Result<Vec<bool>> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    vm.attach_current_thread(|env| {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        names
            .iter()
            .map(|&name| {
                let name = JString::new(env, name)?;
                let said = env
                    .call_method(&activity, jni_str!("checkSelfPermission"), jni_sig!("(Ljava/lang/String;)I"), &[JValue::Object(&name)])?
                    .i()?;
                Ok(said == GRANTED)
            })
            .collect()
    })
}

/// Have the system ask the person for the named permissions, in its own dialog.
fn ask_for(app: &AndroidApp, names: &[&str]) -> jni::errors::Result<()> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    vm.attach_current_thread(|env| {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        let first = JString::new(env, names[0])?;
        let list = env.new_object_array(names.len() as i32, jni_str!("java/lang/String"), &first)?;
        for (at, &name) in names.iter().enumerate().skip(1) {
            let value = JString::new(env, name)?;
            env.set_object_array_element(&list, at, &value)?;
        }
        env.call_method(&activity, jni_str!("requestPermissions"), jni_sig!("([Ljava/lang/String;I)V"), &[JValue::Object(&list), JValue::Int(ASKED)])?;
        Ok(())
    })
}
