//! gpui on a phone. One platform serves Android and iOS: the queue of
//! work, the one window over gpui's wgpu renderer (Vulkan on Android,
//! Metal on iOS), and touches made into presses and scrolls. What only
//! the system can do is a host's, and each phone writes one: Android in
//! `android.rs` (NativeActivity, through `android-activity`) and iOS in
//! `ios.rs` (UIKit, through objc2). See `ARCHITECTURE.md`.
//!
//! Everything but the two hosts compiles on every system, so a desk
//! checks it and runs its tests.

pub mod chosen;
mod coast;
mod dispatcher;
mod display;
mod host;
pub mod kept;
mod platform;
mod shown;
mod touch;
mod window;

#[cfg(target_os = "android")]
pub mod android;
#[cfg(target_os = "android")]
pub mod asset;
#[cfg(target_os = "android")]
pub mod clip;
#[cfg(target_os = "android")]
pub mod inset;
#[cfg(target_os = "android")]
pub mod intent;
#[cfg(target_os = "android")]
pub mod keys;
#[cfg(target_os = "android")]
pub mod link;
#[cfg(target_os = "android")]
pub mod media;
#[cfg(target_os = "android")]
pub mod permit;
#[cfg(target_os = "android")]
pub mod pick;
#[cfg(target_os = "android")]
pub mod said;
#[cfg(target_os = "ios")]
pub mod ios;

pub use dispatcher::{MobileDispatcher, Wake};
pub use display::MobileDisplay;
pub use host::{Ground, Host, Surface};
pub use platform::MobilePlatform;
pub use shown::Shown;
pub use touch::{Phase, SLOP, Touch};
pub use window::MobileWindow;

#[cfg(test)]
mod test;
