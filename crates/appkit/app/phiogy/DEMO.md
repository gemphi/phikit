# The call demo: what is ready (7 December 2026)

A call between the Phiogy window on this PC and Phiogy on the phone,
both on phiegg.com. Plain words: what works, what is broken, what the
user does. The code it rests on is `src/peer` (the call), `src/peer/rtc`
(sound and picture), `src/part/join.rs` (begin, join, leave) and
`android/` (the phone package). RUN.md says how each is built; its
Android part says what the phone asks the person for.

## The short truth

- **The desk carries a real call** when built with `-Rtc`: sound both
  ways, a camera where the PC has one, a shared screen, Mute, End. A
  call between this window and a Chrome page was measured both ways
  (RUN.md section 2). Without `-Rtc` the window joins and carries
  nothing.
- **The phone package carries sound and its camera** (7 December
  2026): `android/build.ps1` builds the real library in by default, the
  microphone and the sound out through `cpal` and Oboe, and the camera
  through Android's own camera2 (`src/peer/rtc/lens.rs`, the front one
  unless another is chosen, turned as the sensor stands). Nobody passes
  a switch for it; `-NoRtc` is for the emulator alone. A phone shares
  no screen: the library's capturer is a desk's, and the call says so.
- **A call is recorded** from its buttons, on the desk and the phone
  alike (`src/peer/rtc/tape.rs`): what you say and what you hear as two
  sound files, and a picture of every tile each second, in a folder of
  the call's own under your videos folder, `phiogy/recording`. Nothing
  is kept unless Record is pressed.
- **The web Phiogy** at `https://phiegg.com/phiogy/#/<room>` in the
  phone's browser carries a call too: two browsers carried sound both
  ways, both cameras, mute and a shared screen (22 November 2026), and
  a window here and a page there are in the same call (FLOW.md step 61,
  seen live 25 November 2026). It is the fallback if the phone package
  fails on the day.

So for the demo: the desk window with `-Rtc` and the phone package,
both signed in, in one room.

## Before the demo (the user)

1. **Desk**, from `phikit`: `target/phiogy_run.ps1 -Verb build -Quick -Rtc`
   (the prebuilt WebRTC is on this disk; nothing is fetched). Close the
   open window first, or the build cannot replace `phiogy.exe`.
2. **Phone app**: `crates/appkit/app/phiogy/android/build.ps1` gives
   `target/mobile/phiogy.apk`; `-Install` puts it on the phone over USB
   (developer options, USB debugging on). Installing is the user's own
   step.
3. **Sign in** on both, with the user's own account: username or email,
   then the code. Nobody else enters these. The phone's sign-in has
   not been tried on a phone yet.
4. **Phone**: unlocked, on the same Wi-Fi as the PC. Without a relay
   WebRTC reaches the same network only (RUN.md section 2, step 4);
   whether phiegg.com's line hands out a relay was not checked here.
5. **Permissions**: the first call on the phone asks for the microphone
   and the camera in one dialog. Say Allow. That call goes on without
   them; the next call has them.

## The call, step by step

| step | desk (window, `-Rtc`) | phone app | phone browser (web Phiogy) |
|---|---|---|---|
| sign in | works, Phiora's code sign-in | the same screens; not tried on a phone | works |
| open a room | works (FLOW 2, 61) | works: the room alone with the bar under it, seen on the emulator and on the phone | works |
| Call, or Call with the camera | works: the window is in the room's call on phiegg.com's line, the room lists it | the buttons are there and join the line with the real library; the first call asks for the microphone and the camera | works |
| the other end hears the ring | "X is calling" and Join by the room's name (FLOW 39) | expected the same, the code is one; not seen on a phone | works |
| Join | works | joins; the desk sees the phone's tile with its name and its level | works |
| hear | hears a browser; hears the phone once it is built with the library | built: the microphone and the sound out through Oboe; **not yet heard by a person** | works |
| see | shows a browser's camera; this PC has no camera of its own, so its tile is the face | built: the front camera through camera2, turned upright; **not yet seen** | works, both cameras |
| Mute, Unmute | works, closes the microphone | the same code: closes the microphone; not yet tried | works |
| camera on, off | works where the PC has one; "The system gave no camera" where not | built, not yet tried; refused leave reads "The system gave no camera" | works |
| share a screen | works, desk only (FLOW 68, 71) | none: a phone shares no screen, and the call says so | watches a desk's screen |
| mute somebody here, volume | works (FLOW 70) | the menu works on the mixer's lines | n/a |
| record the call | Record and Stop recording among the buttons (FLOW 73); tested with the stand-in, a real recording not yet listened to | the same, into the app's own folder; not yet tried | none |
| End | works, the line tells the room | works | works |

## What needs the user, in one place

- Sign in on the desk and on the phone.
- Build and install the phone package (`-Install`), and unlock the phone.
- Allow the microphone and the camera when the phone asks.
- Try one call before the demo: sound and the camera on the phone have
  been built, not yet heard or seen by a person.
- Keep both on one Wi-Fi unless the server's relay is confirmed.

## What was checked for this page

- The code, 7 December 2026: `android/build.ps1` type-checks and
  builds `phiogy` with the `rtc` feature, its default, for `aarch64-linux-android`,
  the library's build having fetched `webrtc-android-arm64-release`
  once; `rtc/lens.rs` is the camera there, `rtc/scene.rs` and
  `rtc/gear.rs` say a phone shares no screen. The same code with `rtc`
  type-checks for Windows.
- The tests: `cargo test -p phiogy --lib -- test::call test::pill
  test::watch test::peer test::app::on_a_phone` (the call's rules, with
  the stand-in): 18 pass, 2 fail. The new
  `call::a_call_is_recorded_into_a_folder_of_its_own_until_it_is_stopped`
  passes. `pill::step_11...` ("the line let it go" never comes after
  End) and `call::step_38...` ("Camera on" still drawn after End) are
  `origin/main`'s: since 27 November the call's button band overflows
  the part, so End is drawn where no press lands; a fix that folds the
  band is in hand in a session of its own.
- Not checked: sound heard by a person on the phone, the phone's camera
  seen on the desk, and a recording listened to. These need the user's
  sign-ins on both ends.
