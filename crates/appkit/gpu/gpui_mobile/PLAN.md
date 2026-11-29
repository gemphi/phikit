# gpui_mobile plan

## The folder

| path | what it is | lines |
| --- | --- | --- |
| `src/gpui_mobile.rs` | the crate's root: the modules, what is public | 30 |
| `src/dispatcher.rs` | workers, the timer thread, the main thread's queue and its wake | 160 |
| `src/host.rs` | `Host` (the system's part), `Surface`, `Ground` | 100 |
| `src/platform.rs` | `MobilePlatform`, gpui's `Platform` | 250 |
| `src/window.rs` | `MobileWindow`, gpui's `PlatformWindow` | 225 |
| `src/shown.rs` | the window shown: renderer, size, callbacks, what the host tells it | 165 |
| `src/display.rs` | the one screen | 40 |
| `src/touch.rs` | fingers as a tap, a pan, a long press (the right button) or a pinch | 230 |
| `src/coast.rs` | a pan let go while moving coasts on, slower each frame (a fling) | 60 |
| `src/kept.rs` | a kept file's free name in the phone's downloads | 20 |
| `src/android.rs` | `AndroidHost`: the poll loop, touches, keys, the surface, the Download folder, a link | 240 |
| `src/inset.rs` | Android: what the system keeps at the top (a cutout) and the foot (the bar of its gestures) | 60 |
| `src/permit.rs` | Android 8 to 10: whether the app may write into Download, and asking for it | 50 |
| `src/link.rs` | Android: an address opened in the phone's browser (`ACTION_VIEW`) | 30 |
| `src/asset.rs` | Android: the package's files copied out | 30 |
| `src/said.rs` | Android: what the activity says, polled; `meanwhile`, slow start-up work on a thread while the app answers the system | 70 |
| `src/intent.rs` | Android: the start intent's `args`, a desk's command line | 55 |
| `src/media.rs` | Android: a kept file told to the media index (`MediaScannerConnection`) | 35 |
| `src/ios.rs` | `IosHost`: `PhiView`, `PhiDelegate`, the display link, the keyboard | 245 |
| `src/test.rs`, `src/test/` | touches (tap, pan, fling, long press, pinch), and a kept file's name, at a desk | 180 |

## Around it

| path | what it is |
| --- | --- |
| `gpu/gpui_platform/src/gpui_platform.rs` | picks `MobilePlatform` on android and ios |
| `appkit/src/screen/phone.rs` | a phone's start: the activity, the person's folder, the package's files |
| `phiogy/src/phone.rs` | `android_main`, `phiogy_main` |
| `phiogy/android/` | `AndroidManifest.xml`, `build.ps1` (the package, no Gradle; `-Abi x86_64` for the emulator), `res.ps1` (the icon and the start screen from the mark and the look), `emulator.ps1` |
| `phiogy/apple/` | `Phiogy.xcodeproj`, `main.m`, `Info.plist`, `phiogy.xcconfig`, `build.sh` (ios, sim, mac) |

## The order of the work

```mermaid
flowchart LR
    a["1 shared platform<br/>checked and tested at a desk"] --> b["2 Android host<br/>checked for aarch64-linux-android"]
    b --> c["3 APK<br/>android/build.ps1"]
    a --> d["4 iOS host<br/>checked for aarch64-apple-ios"]
    d --> e["5 Xcode project<br/>built on the Mac"]
    c --> f["6 on a phone:<br/>adb install, a person's eye"]
    e --> f
    f -.-> g["7 the keyboard shown<br/>where a field is pressed"]
    f --> h["8 fling, pinch, long press,<br/>safe areas, links, icon on Android"]
    h -.-> i["9 copy and open a file on Android,<br/>links and safe areas on iOS"]
```
