# gpui_mobile to do

## On a phone
- [ ] Run the APK on an Android phone (`android/build.ps1 -Install`) and look: the room, a tap, a scroll, the dark look.
- [x] The Android emulator on this PC (`android/emulator.ps1 -Build`, x86_64): signed in as a seeded member, the room, the account drawer, a tap, a swipe that scrolls, "Save a copy" into Download (2026-11-28).
- [x] Phiogy's site, read over the network before the window, no longer makes Android call it not responding: it is read on a thread of its own while the app answers the system (`said::meanwhile`), and a whole download ends within `whole` (Phiogy `data/net.tsv`).
- [x] The site's files kept on the phone: what the app's server gave is kept in the phone's cache and read from there on the next start, with a fresh copy fetched behind it for the time after (Phiogy `src/site/near.rs`, `site.near` in `data/app.tsv`).
- [ ] The window first, with what is read coming in behind it, so even the first start shows the app at once (Phiogy builds its app from the site, so it needs to stand without one first).
- [x] Phiogy tells Phiora the system it runs on (`data/phiora.tsv` `agent` with `{system}`), so a phone's session reads "Browser on Android".
- [ ] The room's picture card is cut on the phone's width (the landscape shows under the face).
- [ ] Run on an iPhone (`apple/build.sh ios TEAMID`) and in the simulator (`apple/build.sh sim`).

## touch
- [x] A tap: press and let-go on the lift; a pan: the wheel.
- [ ] A pan that coasts after the finger lifts (fling), slowing as a phone's lists do.
- [ ] Two fingers: gpui's `PinchEvent`.
- [ ] A long press as the right button, where the app has a menu there.

## keyboard
- [x] Letters, backspace and enter reach gpui as keys (Android key events, iOS `UIKeyInput`).
- [x] Android: appkit says when a line takes the keys, so the keyboard is shown, and put away after. Every caret is drawn through one `PPaint::caret`, the sheet keeps that one was, and the screen calls `phone::keyboard` when that changes (`android::keyboard`).
- [ ] iOS: the same call to the host's keyboard (`ios.rs` has it; `phone::keyboard` does not reach it yet).
- [ ] Android: text the keyboard sends as a whole (`InputEvent::TextEvent` is GameActivity's; NativeActivity gets keys).

## window
- [ ] Safe areas: the notch and the home bar, as insets the stage lays out inside.
- [ ] Android: draw on the choreographer's beat rather than polling a frame's time.
- [ ] iOS: the UIScene life cycle (a scene delegate, `UIWindow(windowScene:)`), which Apple will ask for; today the window is made on the main screen.
- [ ] Recover a lost GPU device (`WgpuRenderer::recover`).

## host
- [x] A file kept (`Save`, the download buttons): no dialog; it goes to the phone's downloads under its own name, numbered when taken (`kept.rs`). Android: the shared `Download` folder, and the media index is told at once (`media.rs`), so Files lists it; iOS: the app's Documents, shown in Files.
- [x] Android: HTTPS trusts the phone's own roots (`SSL_CERT_DIR`), and `temp_dir` is the app's cache (appkit `screen/phone.rs`).
- [x] Android: the words a desk takes on its command line come in the start intent's `args` (`intent.rs`).
- [x] Android: choose files (`prompt_for_paths`): the system's picker of documents (`pick.rs`, phiogy `android/java` `Pick`, a fragment that hears the picker's answer), any kind, several at once where the app asks for several; each copied into the app's `files/chosen` (`chosen.rs`), their paths the answer. No permission: the pick is the person's leave.
- [ ] iOS: choose files through `UIDocumentPickerViewController` into `IosHost::choose` (the same `chosen::wait` / `chosen::answer`); until then the control answers nothing chosen. Not written: it cannot be built or tried from Windows.
- [x] Android 8 to 10: ask for `WRITE_EXTERNAL_STORAGE` at run time (`permit.rs`), or the copy into Download is refused.
- [x] Android: any permission by its name (`permit::leave`), several in one dialog: a call asks for the microphone and the camera when it is begun or joined (phiogy `src/part/join.rs`, appkit `screen::phone::permit`). Nothing listens for the answer: the first call goes on without, the next has it.
- [x] Android: a picture taken with the phone's own camera (`snap.rs`, phiogy `android/java` `Snap`, a fragment; `Shot`, the provider that lends the camera a file of the cache), answered as a file chosen is (`chosen.rs`); the fragment asks the system for the camera's leave where it is wanting, after the app's own screen said why (phiogy `part/permit.rs`). Appkit `PDeed::Snap`; a desk asks for a file instead.
- [x] Android: the sheet for sharing (`share.rs`, phiogy `android/java` `Share`, `ACTION_SEND` with a text). Appkit `PDeed::Share`; a desk copies the text.
- [ ] iOS: the camera (`UIImagePickerController`) and the sheet (`UIActivityViewController`) the same way; until then `screen/phone.rs` answers there as a desk does.
- [ ] Tell the person where the file went (a notice on the stage), since no dialog showed it.
- [ ] Android: open a link and copy through Java (`ClipboardManager`, an `ACTION_VIEW` intent).
- [ ] iOS: open a link (`openURL:options:completionHandler:`).
- [ ] The package's icon (Android `mipmap`, iOS `AppIcon`) from Phiogy's mark.
