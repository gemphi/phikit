//! Android's picker of the person's files, for files chosen
//! (`chosen.rs`). It is the system's picker of documents
//! (`ACTION_OPEN_DOCUMENT`, any kind: pictures, videos, any other file),
//! which needs no permission: the pick is the person's leave. Where the
//! app asks for several, several can be chosen at once.
//!
//! A NativeActivity hears nothing of an activity it started, so a few
//! lines of Java of its own do the asking (phiogy `android/java`,
//! `Pick`: a fragment, which hears the answer for the activity it is
//! added to, so the activity stays as it is). It hands the files back by
//! `Pick.picked`, a method of Java's this file writes: one call a file,
//! an open file and its name, the last call saying it is the last; from
//! a thread of Java's own, where the copies are made.

use std::ffi::c_void;
use std::fs::File;
use std::os::fd::FromRawFd;
use std::sync::Mutex;

use android_activity::AndroidApp;
use jni::errors::LogErrorAndDefault;
use jni::objects::{JClass, JObject, JString};
use jni::sys::{jboolean, jint};
use jni::{EnvUnowned, JValue, NativeMethod, jni_sig, jni_str};

/// The Java that asks, by the name its class is found by.
const CLASS: &str = "com.phiegg.phiogy.Pick";

/// The files handed over so far for the question asked, until the last.
static GATHERED: Mutex<Vec<(File, String)>> = Mutex::new(Vec::new());

/// Show the picker, for one file or several; what is chosen answers the
/// question `chosen::wait` keeps. A picker that cannot be shown answers
/// at once: nothing chosen.
pub fn ask(app: &AndroidApp, many: bool) {
    _ = GATHERED.lock().map(|mut gathered| gathered.clear());
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let asked = vm.attach_current_thread(|env| -> jni::errors::Result<()> {
        let activity = unsafe { JObject::from_raw(env, app.activity_as_ptr() as _) };
        // The app's own classes are found by the activity's loader: a thread of the app's sees only Android's.
        let loader = env.call_method(&activity, jni_str!("getClassLoader"), jni_sig!("()Ljava/lang/ClassLoader;"), &[])?.l()?;
        let name = JString::new(env, CLASS)?;
        let class = env.call_method(&loader, jni_str!("loadClass"), jni_sig!("(Ljava/lang/String;)Ljava/lang/Class;"), &[JValue::Object(&name)])?.l()?;
        let class = env.cast_local::<JClass>(class)?;
        // SAFETY: `picked` is a static method's function of exactly that signature.
        let told = unsafe { NativeMethod::from_raw_parts(jni_str!("picked"), jni_str!("(ILjava/lang/String;Z)V"), picked as *mut c_void) };
        unsafe { env.register_native_methods(&class, &[told])? };
        env.call_static_method(&class, jni_str!("ask"), jni_sig!("(Landroid/app/Activity;Z)V"), &[JValue::Object(&activity), JValue::Bool(many)])?;
        Ok(())
    });
    asked.err().into_iter().for_each(|error| {
        log::warn!("the picker of files could not be shown: {error:?}");
        crate::chosen::answer(Vec::<(File, String)>::new());
    });
}

/// `Pick.picked(int file, String name, boolean last)`: a file chosen, as
/// a file open for reading that is now the app's to close, and its name;
/// a file below zero hands nothing (nothing chosen, or one that could
/// not be opened). On the last, what was handed answers the question.
extern "system" fn picked<'local>(mut env: EnvUnowned<'local>, _class: JClass<'local>, file: jint, name: JString<'local>, last: jboolean) {
    env.with_env(|env| -> jni::errors::Result<()> {
        let name = match name.is_null() {
            true => String::new(),
            false => name.try_to_string(env)?,
        };
        // SAFETY: Java detached the file from its own keeping (`detachFd`): it is open, and no one else closes it.
        let chosen = (file >= 0).then(|| unsafe { File::from_raw_fd(file) });
        let mut gathered = GATHERED.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        gathered.extend(chosen.map(|file| (file, name)));
        let handed = match last {
            true => std::mem::take(&mut *gathered),
            false => return Ok(()),
        };
        drop(gathered);
        crate::chosen::answer(handed);
        Ok(())
    })
    .resolve::<LogErrorAndDefault>()
}
