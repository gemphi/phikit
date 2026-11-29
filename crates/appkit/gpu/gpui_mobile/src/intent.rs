//! What an Android app was started with: its intent. An app on a desk
//! takes words on its command line; on a phone, `adb shell am start`
//! gives the same words as the intent's `args` extra,
//!
//! `adb shell am start -n <package>/android.app.NativeActivity --es args "--local --demo <id>"`
//!
//! and the app reads them here. Started from the launcher, there are none.

use android_activity::AndroidApp;
use jni::objects::JString;
use jni::refs::Global;

jni::bind_java_type! {
    Intent => "android.content.Intent",
    methods {
        fn get_string_extra(name: JString) -> JString,
    }
}

jni::bind_java_type! {
    Activity => "android.app.Activity",
    type_map {
        Intent => "android.content.Intent",
    },
    methods {
        fn get_intent() -> Intent,
    }
}

/// The name of the intent's extra that holds the words.
const ARGS: &str = "args";

/// The words the app was started with, split at spaces as a shell
/// splits a line; none when it was started without them.
pub fn words(app: &AndroidApp) -> Vec<String> {
    let vm = unsafe { jni::JavaVM::from_raw(app.vm_as_ptr() as _) };
    let said = vm.attach_current_thread(|env| -> jni::errors::Result<Option<String>> {
        let activity: jni::sys::jobject = app.activity_as_ptr() as _;
        let activity = unsafe { env.as_cast_raw::<Global<Activity>>(&activity)? };
        let intent = activity.as_ref().get_intent(env)?;
        let name = JString::new(env, ARGS)?;
        let extra = intent.get_string_extra(env, &name)?;
        match extra.is_null() {
            true => Ok(None),
            false => extra.try_to_string(env).map(Some),
        }
    });
    match said {
        Ok(said) => said.unwrap_or_default().split_whitespace().map(str::to_string).collect(),
        Err(error) => {
            log::warn!("the intent's words could not be read: {error:?}");
            Vec::new()
        }
    }
}
