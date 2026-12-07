//! Android's camera, for a picture taken now (`chosen.rs` answers with
//! it as with a file chosen). It is the system's own camera app
//! (`ACTION_IMAGE_CAPTURE`), handed a place of the app's to write the
//! picture into; the camera needs the person's leave, which the app's
//! manifest names (`CAMERA`) and the Java asks for where it is wanting,
//! after the app's own screen said why (phiogy `part/permit.rs`).
//!
//! A NativeActivity hears nothing of an activity it started, so a few
//! lines of Java of its own do the asking (phiogy `android/java`,
//! `Snap`: a fragment, as `Pick` is for the picker; `Shot`: the
//! provider that lends the camera the place to write). The picture
//! comes back by `Snap.taken`, a method of Java's this file writes: the
//! picture as an open file and its name; a file below zero is none
//! taken, or no leave given.

use std::ffi::c_void;
use std::fs::File;
use std::os::fd::FromRawFd;

use android_activity::AndroidApp;
use jni::errors::LogErrorAndDefault;
use jni::objects::{JClass, JObject, JString};
use jni::sys::jint;
use jni::{EnvUnowned, JValue, NativeMethod, jni_sig, jni_str};

/// The Java that asks, by the name its class is found by.
const CLASS: &str = "com.phiegg.phiogy.Snap";

/// Open the camera; the picture taken answers the question
/// `chosen::wait` keeps. A camera that cannot be opened answers at
/// once: nothing taken.
pub fn ask(app: &AndroidApp) {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let asked = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        // The app's own classes are found by the activity's loader: a thread of the app's sees only Android's.
        let loader = env.call_method(&activity, jni_str!("getClassLoader"), jni_sig!("()Ljava/lang/ClassLoader;"), &[])?.l()?;
        let name = JString::new(env, CLASS)?;
        let class = env.call_method(&loader, jni_str!("loadClass"), jni_sig!("(Ljava/lang/String;)Ljava/lang/Class;"), &[JValue::Object(&name)])?.l()?;
        let class = env.cast_local::<JClass>(class)?;
        // SAFETY: `taken` is a static method's function of exactly that signature.
        let told = unsafe { NativeMethod::from_raw_parts(jni_str!("taken"), jni_str!("(ILjava/lang/String;)V"), taken as *mut c_void) };
        unsafe { env.register_native_methods(&class, &[told])? };
        env.call_static_method(&class, jni_str!("ask"), jni_sig!("(Landroid/app/Activity;)V"), &[JValue::Object(&activity)])?;
        Ok(())
    });
    asked.err().into_iter().for_each(|error| {
        log::warn!("the camera could not be opened: {error:?}");
        crate::chosen::answer(Vec::<(File, String)>::new());
    });
}

/// `Snap.taken(int file, String name)`: the picture taken, as a file
/// open for reading that is now the app's to close, and its name; a file
/// below zero is none (nothing taken, no leave, or one that could not be
/// read). It answers the question.
extern "system" fn taken<'local>(mut env: EnvUnowned<'local>, _class: JClass<'local>, file: jint, name: JString<'local>) {
    env.with_env(|env| -> jni::errors::Result<()> {
        let name = match name.is_null() {
            true => String::new(),
            false => name.try_to_string(env)?,
        };
        // SAFETY: Java detached the file from its own keeping (`detachFd`): it is open, and no one else closes it.
        let taken = (file >= 0).then(|| unsafe { File::from_raw_fd(file) });
        crate::chosen::answer(taken.map(|file| (file, name)).into_iter().collect());
        Ok(())
    })
    .resolve::<LogErrorAndDefault>()
}
