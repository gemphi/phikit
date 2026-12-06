# gpui_mobile to do

## On a phone
- [ ] Run the APK on an Android phone (`android/build.ps1 -Install`) and look: the room, a tap, a scroll, the dark look.
- [x] The Android emulator on this PC (`android/emulator.ps1 -Build`, x86_64): signed in as a seeded member, the room, the account drawer, a tap, a swipe that scrolls, "Save a copy" into Download (2026-11-28).
- [x] Phiogy's site, read over the network before the window, no longer makes Android call it not responding: it is read on a thread of its own while the app answers the system (`said::meanwhile`), and a whole download ends within `whole` (Phiogy `data/net.tsv`).
- [x] The site's files kept on the phone: what the app's server gave is kept in the phone's cache and read from there on the next start, with a fresh copy fetched behind it for the time after (Phiogy `src/site/near.rs`, `site.near` in `data/app.tsv`).
- [x] While it starts, the system shows Phiogy's ground with its mark: the Android 12+ start screen (`values-v31`), the window's background before that (`android/res.ps1` makes both from the mark and the look). Seen from the launcher on the emulator (2026-11-29).
- [ ] The window first, with what is read coming in behind it, so even the first start shows the app at once (Phiogy builds its app from the site, so it needs to stand without one first). Until then about half a second of black shows between the start screen and the first frame: a NativeActivity takes its window's surface, so nothing of the system's draws there.
- [x] Phiogy tells Phiora the system it runs on (`data/phiora.tsv` `agent` with `{system}`), so a phone's session reads "Browser on Android".
- [x] The room's picture card was cut on the phone's width: the people's column no longer stands over a room on a phone (Phiogy `room.share` 0); a person opens from their face.
- [x] Leaving with Back and opening the app again no longer crashes: the process outlives the activity, and Android starts `android_main` anew on a new thread, so the activity kept is replaced at each start (`android::begin`), not kept from the first (2026-11-30, seen on the emulator).
- [ ] Leaving with Back logs a panic as the app ends ("app was released before async operation completed", gpui `async_context.rs:32`): a task still running when gpui lets the app go. Harmless to the next start, but it should end quietly.
- [ ] Run on an iPhone (`apple/build.sh ios TEAMID`) and in the simulator (`apple/build.sh sim`).

## touch
- [x] A tap: press and let-go on the lift; a pan: the wheel.
- [x] A pan that coasts after the finger lifts (fling), slowing as a phone's lists do (`coast.rs`), read from each touch's own time (Android `event_time`); a quick flick says much of its way only as it lifts, and that is panned too. Seen on the emulator: a flick goes days further than a slow pan of the same length.
- [x] Two fingers: gpui's `PinchEvent` (iOS: `multipleTouchEnabled`). appkit has nothing that zooms yet, so nothing answers it.
- [x] A long press as the right button (`HOLD`, half a second). appkit listens to the left button only, so nothing has a menu there yet.

## keyboard
- [x] Letters, backspace and enter reach gpui as keys (Android key events, iOS `UIKeyInput`).
- [x] The keyboard shown where the person types (Android): every field draws its caret through `PPaint::caret`, the sheet notes it (`PSheet::typing`), and a press on that field's row asks for the keyboard (`screen/phone.rs keyboard`, `keys.rs`); it goes when no field takes the keys, and never opens by itself (`stateHidden`). What it covers is laid out above it (`inset.rs`, the content rectangle). Seen on the emulator, 2026-11-30.
- [ ] iOS: the same through `IosHost::keyboard`.
- [x] Android: every letter the keyboard sends reaches the app: the activity's own view (phiogy `android/java`, `PhiogyActivity`) takes the keyboard and hands each letter on as a key, a word still composed replaced as it changes. Typed on the emulator's own keys.

## window
- [x] Android: the cutout at the top and the bar of the gestures at the foot (`inset.rs`, appkit `PStage::inset(top, foot)`): the room's status and a modal end over the bar (seen on the emulator).
- [ ] iOS: the safe area (`safeAreaInsets`) into the same `PStage::inset`.
- [ ] Android: draw on the choreographer's beat rather than polling a frame's time.
- [ ] iOS: the UIScene life cycle (a scene delegate, `UIWindow(windowScene:)`), which Apple will ask for; today the window is made on the main screen.
- [ ] Recover a lost GPU device (`WgpuRenderer::recover`).

## host
- [x] A file kept (`Save`, the download buttons): no dialog; it goes to the phone's downloads under its own name, numbered when taken (`kept.rs`). Android: the shared `Download` folder, and the media index is told at once (`media.rs`), so Files lists it; iOS: the app's Documents, shown in Files.
- [x] Android: HTTPS trusts the phone's own roots (`SSL_CERT_DIR`), and `temp_dir` is the app's cache (appkit `screen/phone.rs`).
- [x] Android: the words a desk takes on its command line come in the start intent's `args` (`intent.rs`).
- [x] Android 8 to 10: `WRITE_EXTERNAL_STORAGE` asked for at run time (`permit.rs`); until it is granted a copy goes to the app's own Download folder. Not tried: the emulator is Android 14.
- [x] Tell the person where the file went: appkit tells the app `kept <path>` (`screen/errand.rs`), and Phiogy's status line says "Saved to Download/<name>" for `status.kept` seconds (seen on the emulator).
- [x] Android: open a link (`link.rs`, an `ACTION_VIEW` intent). Nothing in Phiogy opens one yet, so it is not seen.
- [x] Android: choose a file (`prompt_for_paths`): the system's photo picker (`pick.rs`, phiogy `android/java` `Pick`, a fragment that hears the picker's answer), the picture copied into the app's `files/chosen` (`chosen.rs`), its path the answer; so the composer's picture control posts on a phone as on a desk.
- [ ] iOS: choose a file through `PHPickerViewController` into `IosHost::choose` (the same `chosen::wait` / `chosen::answer`); until then the picture control answers nothing chosen. Not written: it cannot be built or tried from Windows.
- [ ] Android: copy through Java (`ClipboardManager`, which wants a thread with a Looper); and open a kept file in its own app (`Launch`, which wants a content address).
- [ ] iOS: open a link (`openURL:options:completionHandler:`).
- [x] Android: the launcher's icon, an adaptive icon of the mark on the look's ground (`android/res.ps1`; seen on the emulator).
- [ ] iOS: `AppIcon` from the same mark.
