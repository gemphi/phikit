//! Android's picker of the person's pictures, for a file chosen
//! (`chosen.rs`). It is the system's photo picker (`ACTION_PICK_IMAGES`,
//! Android 13 and later; before that the system's picker of openable
//! pictures), which needs no permission: the pick is the person's leave.
//!
//! A NativeActivity hears nothing of an activity it started, so a few
//! lines of Java of its own do the asking (phiogy `android/java`,
//! `Pick`: a fragment, which hears the answer for the activity it is
//! added to, so neither the activity nor the manifest change). It hands
//! the picture back by `Pick.picked`, a method of Java's this file
//! writes: an open file of the picture and its name, from a thread of
//! Java's own; the copy is made there.

use std::ffi::c_void;
use std::fs::File;
use std::os::fd::FromRawFd;

use android_activity::AndroidApp;
use jni::errors::LogErrorAndDefault;
use jni::objects::{JClass, JObject, JString};
use jni::sys::jint;
use jni::{EnvUnowned, JValue, NativeMethod, jni_sig, jni_str};

/// The Java that asks, by the name its class is found by.
const CLASS: &str = "com.phiegg.phiogy.Pick";

/// Show the picker; what is chosen answers the question `chosen::wait`
/// keeps. A picker that cannot be shown answers at once: nothing chosen.
pub fn ask(app: &AndroidApp) {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let asked = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        // The app's own classes are found by the activity's loader: a thread of the app's sees only Android's.
        let loader = env.call_method(&activity, jni_str!("getClassLoader"), jni_sig!("()Ljava/lang/ClassLoader;"), &[])?.l()?;
        let name = JString::new(env, CLASS)?;
        let class = env.call_method(&loader, jni_str!("loadClass"), jni_sig!("(Ljava/lang/String;)Ljava/lang/Class;"), &[JValue::Object(&name)])?.l()?;
        let class = env.cast_local::<JClass>(class)?;
        // SAFETY: `picked` is a static method's function of exactly that signature.
        let told = unsafe { NativeMethod::from_raw_parts(jni_str!("picked"), jni_str!("(ILjava/lang/String;)V"), picked as *mut c_void) };
        unsafe { env.register_native_methods(&class, &[told])? };
        env.call_static_method(&class, jni_str!("ask"), jni_sig!("(Landroid/app/Activity;)V"), &[JValue::Object(&activity)])?;
        Ok(())
    });
    asked.err().into_iter().for_each(|error| {
        log::warn!("the picker of pictures could not be shown: {error:?}");
        crate::chosen::answer(None::<(File, &str)>);
    });
}

/// `Pick.picked(int file, String name)`: the picture chosen, as a file
/// open for reading that is now the app's to close, and its name; a
/// file below zero for nothing chosen.
extern "system" fn picked<'local>(mut env: EnvUnowned<'local>, _class: JClass<'local>, file: jint, name: JString<'local>) {
    env.with_env(|env| -> jni::errors::Result<()> {
        let name = match name.is_null() {
            true => String::new(),
            false => name.try_to_string(env)?,
        };
        // SAFETY: Java detached the file from its own keeping (`detachFd`): it is open, and no one else closes it.
        let chosen = (file >= 0).then(|| unsafe { File::from_raw_fd(file) });
        crate::chosen::answer(chosen.as_ref().map(|from| (from, name.as_str())));
        Ok(())
    })
    .resolve::<LogErrorAndDefault>()
}
