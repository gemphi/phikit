# gpui_mobile specs

One row a requirement. "System source" is the binding the host calls,
in the crate cargo keeps (`~/.cargo/registry/src/index.crates.io-*/`);
"reference" is the gpui code it follows.

| part | must | system source | reference | today |
| --- | --- | --- | --- | --- |
| platform | be gpui's `Platform` on both phones | - | `gpui_web/src/platform.rs` | built |
| dispatcher | run main-thread work only on the main thread, when the host wakes it | `android-activity-0.6.1/src/lib.rs:901` `create_waker` | `gpui_linux/src/linux/dispatcher.rs` | built |
| dispatcher | run delayed work when due | - | `gpui_linux/src/linux/dispatcher.rs` (timer thread) | built |
| window | draw through wgpu on the system's surface | `ndk-0.9.0/src/native_window.rs` `impl rwh_06::HasWindowHandle` | `gpui_wgpu/src/wgpu_renderer.rs:186` `WgpuRenderer::new` | built |
| window | keep its pictures when the surface goes and comes back | `android-activity-0.6.1/src/lib.rs:470,477` `InitWindow`, `TerminateWindow` | `gpui_wgpu/src/wgpu_renderer.rs:1700,1717` `unconfigure_surface`, `replace_surface` | built |
| window | never block on present while the app comes and goes | - | `gpui_wgpu/src/wgpu_renderer.rs:72` (Mailbox, "mobile platforms") | built |
| touch | a tap is a press and a let-go; a pan turns the wheel | `android-activity-0.6.1/src/input.rs:223` `MotionAction`; `objc2-ui-kit-0.3.2/src/generated/UITouch.rs:181` `locationInView` | `gpu/src/gestures.rs` (gpui's own words for it) | built |
| touch | a pan let go while moving coasts on, slower each frame | - | Android's `OverScroller` (a list's fling) | built |
| touch | a finger held still is the right button | - | `gpu/src/interactive.rs` `MouseButton::Right` | built; appkit listens to the left button only |
| touch | two fingers are a pinch by how far apart they grow | `UIView.rs` `setMultipleTouchEnabled` | `gpui_linux/src/linux/wayland/client.rs:2384` `PinchEvent` | built; appkit has nothing that zooms yet |
| window | lay out between the cutout and the bar of the gestures | `WindowInsets` `getDisplayCutout`, `getStableInsetBottom` | `appkit/pui/window/stage.rs` `inset` | Android built; iOS to do |
| files | a copy into Download on Android 8 to 10 | `Activity.checkSelfPermission`, `requestPermissions` | - | built (asked for; the app's own folder until granted) |
| link | an address opened in the phone's browser | `Intent.ACTION_VIEW`, `startActivity` | `gpui_web/src/platform.rs` `open_url` | Android built; iOS to do |
| icon | the launcher's icon and the start screen from the app's mark | `<adaptive-icon>`, `windowBackground` | `phiogy/asset/icon/phiogy.svg` | Android built; iOS to do |
| keys | letters typed, backspace, enter | `android-activity-0.6.1/src/lib.rs:1250` `device_key_character_map`; `UITextInput.rs:18-26` `UIKeyInput` | `appkit/src/screen/key.rs` | built |
| keyboard | shown where the person types | `android-activity-0.6.1/src/lib.rs:1071` `show_soft_input`; `UIResponder.rs:365` `becomeFirstResponder` | - | the host can; appkit does not ask yet |
| iOS view | a Metal layer | `UIView.rs:400` `layerClass` | `gpui_macos` (Metal) | built |
| iOS frames | one a screen refresh | `objc2-quartz-core` `CADisplayLink` | `gpui_web/src/window.rs` (requestAnimationFrame) | built |
| iOS start | UIKit owns the main thread | `objc2-ui-kit-0.3.2/src/application.rs:87` `UIApplication::main` | - | built |
| dark | follow the system | `ndk` `UiModeNight`; `userInterfaceStyle` | `gpui_web/src/platform.rs` `window_appearance` | built |
| copy | the system's clipboard | `UIPasteboard.rs:140,376` | `gpui_web/src/platform.rs` | iOS built; Android to do |
| files | the app's own folder | `android-activity-0.6.1/src/lib.rs:1272` `internal_data_path` | `appkit/src/service/store.rs` `PStore::user` | built |
