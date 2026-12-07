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
- **The phone package carries no sound and no picture.** It is built
  without `rtc` (`android/build.ps1`), so its call uses the stand-in
  engine: the phone joins, the room on both ends shows it among the
  callers, and nothing is sent or heard. `build.ps1 -Rtc` builds the
  real library in, untried: it fetches the prebuilt WebRTC for Android
  from GitHub, which is the user's decision. Even with it, the phone
  has no camera path (`rtc/camera.rs` is Windows only) and no screen
  sharing (the library's capturer is a desk's). Sound through `cpal`
  and Oboe would be the first thing to try.
- **The call that carries sound to a phone today is the web Phiogy**
  at `https://phiegg.com/phiogy/#/<room>` in the phone's browser. Two
  browsers carried sound both ways, both cameras, mute and a shared
  screen (22 November 2026). A window here and a page there are in the
  same call (FLOW.md step 61, seen live 25 November 2026).

So for the demo: the desk window with `-Rtc` and the phone's browser
on the web Phiogy carry the call. The phone app shows the room, the
ring and who is in the call, and is mute.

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
| Call, or Call with the camera | works: the window is in the room's call on phiegg.com's line, the room lists it | the buttons are there and join the line; nothing is carried | works |
| the other end hears the ring | "X is calling" and Join by the room's name (FLOW 39) | expected the same, the code is one; not seen on a phone | works |
| Join | works | joins; the desk sees the phone's tile with its name, no camera, no level | works |
| hear | hears a browser; hears nothing from the phone app | **broken**: plays nothing, sends nothing (no `rtc`) | works |
| see | shows a browser's camera; this PC has no camera of its own, so its tile is the face | **broken**: no camera on Android at all | works, both cameras |
| Mute, Unmute | works, closes the microphone | the button works; there is nothing to mute | works |
| camera on, off | works where the PC has one; "The system gave no camera" where not | **broken** | works |
| share a screen | works, desk only (FLOW 68, 71) | none: a phone shares no screen | watches a desk's screen |
| mute somebody here, volume | works (FLOW 70) | the menu works; no sound to change | n/a |
| End | works, the line tells the room; where the stream is narrow the call's buttons fold into lines, so End is never past the call's edge | works | works |

## The phone's own flows (7 December 2026)

What Snapchat's phone has that the user asked for, and what each asks
the person for, and when (`FLOW.md` steps 78 to 81):

| flow | what the phone asks | when |
|---|---|---|
| a picture for the room, with the camera control beside the one for files | the camera: first the app's own screen "Take pictures in phiogy" (Allow, Not now), then the system's dialog, once | the first press on the camera control; granted, never again |
| a call (Call, Call with the camera) | the microphone and the camera: first the app's own screen "Talk in calls", then the system's one dialog for both | the first call; it goes on without them while the dialog is up, the next call has them |
| the work drawer | the photos and videos: first the app's own screen "See your photos in phiogy", then the system's dialog (Android 13 and later: pictures and videos; before: the storage) | the first time the drawer opens |
| Change picture on Edit profile | nothing of its own: Take a picture asks as the camera control does, Pick one from your files opens the system's picker, which needs no leave | - |
| Share on a picture, a file, a profile | nothing: the phone's own sheet opens with the thing's address | - |

Not now on any screen goes back; the next press shows the screen again.
Allow once, and the screen is not shown again while the app runs; what
the person then says in the system's dialog holds from the next time
(Android remembers it). The picture of the account goes to Phiora at
`POST /me/picture`, which Phiora does not answer yet (TODO.md): the
picture is the person's in the app at once, and the screen says what
Phiora said. Not tried on the phone: the user installs the package.

## What needs the user, in one place

- Sign in on the desk and on the phone.
- Build and install the phone package (`-Install`), and unlock the phone.
- Allow the microphone and the camera when the phone asks, after the
  app's own screen said why (Allow there first).
- Decide whether to download the Android WebRTC (`build.ps1 -Rtc`),
  and try it before the demo; it has not been tried.
- Keep both on one Wi-Fi unless the server's relay is confirmed.

## What was checked for this page

- The code: `android/build.ps1` builds `phiogy` with no `rtc` feature;
  `src/run/caller.rs` gives such a build the stand-in engine;
  `rtc/camera.rs` opens a camera on Windows only; `rtc/gear.rs` and
  `rtc/scene.rs` share screens through the library's desktop capturer,
  which its build leaves out on Android.
- The tests: `cargo test -p phiogy --lib -- test::call test::pill
  test::peer test::watch` (the call's rules, with the stand-in): 18
  pass. `pill::step_11...` and `call::step_38...` failed at the End
  step because the call's band of seven buttons ran past the call's
  edge where the stream is narrow, so the press on End fell beside the
  call; the band now folds into lines, and both pass, alone and in the
  batch. `peer::two_windows_join_a_room...` passes alone and in the
  batch on one thread; its 4 s wait can run out on a machine at 100%
  CPU.
- Not checked: a call with a phone in the room. The phone was not on
  USB while this was written, and nothing was installed on it.
