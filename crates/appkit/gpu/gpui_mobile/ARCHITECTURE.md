# gpui_mobile

gpui on a phone: one platform for Android and iOS. Solid is built,
dashed is still to do (`TODO.md`).

## The crates

```mermaid
flowchart LR
    app["phiogy<br/>src/phone.rs"] --> screen["appkit<br/>screen/phone.rs"]
    screen --> pick["gpui_platform<br/>current_platform()"]
    pick -->|android, ios| mobile["gpui_mobile"]
    pick -->|windows| win["gpui_windows"]
    pick -->|macos| mac["gpui_macos"]
    pick -->|wasm| web["gpui_web"]
    mobile --> wgpu["gpui_wgpu<br/>renderer, cosmic text"]
    web --> wgpu
    mobile --> gpui["gpui"]
```

## The modules

```mermaid
flowchart TB
    platform["platform.rs<br/>MobilePlatform: gpui's Platform"] --> dispatcher["dispatcher.rs<br/>workers, timer, main queue"]
    platform --> window["window.rs<br/>MobileWindow: gpui's PlatformWindow"]
    platform --> display["display.rs<br/>the one screen"]
    platform --> host["host.rs<br/>Host trait, Surface, Ground"]
    window --> shown["shown.rs<br/>the window shown: renderer, size, callbacks"]
    shown --> touch["touch.rs<br/>finger: tap or pan"]
    host --> android["android.rs<br/>AndroidHost: NativeActivity"]
    host --> ios["ios.rs<br/>IosHost: UIKit, PhiView"]
    android --> pick["pick.rs · snap.rs<br/>the picker, the camera (Java fragments)"]
    pick --> chosen["chosen.rs<br/>one question, files copied in"]
    android --> share["share.rs<br/>the sheet for sharing"]
    android --> permit["permit.rs<br/>leave, by a permission's name"]
    shown -.-> fling["fling: a pan that coasts"]
    shown -.-> pinch["pinch: two fingers"]
```

## One turn of a phone's loop

```mermaid
sequenceDiagram
    participant S as system
    participant H as host
    participant D as dispatcher
    participant W as shown window
    participant G as gpui
    S->>H: window came / went / resized, focus
    H->>W: gained / lost / resized / active
    H->>D: drain the main queue
    D->>G: run main-thread work
    S->>H: touches, keys
    H->>W: feel(id, phase, at) / key(name, text)
    W->>G: mouse down+up (tap), scroll wheel (pan), key down
    H->>W: frame()
    W->>G: request_frame: draw if dirty
```

## A finger

```mermaid
stateDiagram-v2
    [*] --> Down: Down (pointer moves there)
    Down --> Down: Move within the slop
    Down --> Pan: Move past the slop (wheel Started, the whole way)
    Pan --> Pan: Move (wheel Moved, by the step)
    Down --> [*]: Up (press and let-go where it went down)
    Pan --> [*]: Up (wheel Ended)
    Down --> [*]: Cancel (nothing)
    Pan --> [*]: Cancel (wheel Cancelled)
```

## Starting

```mermaid
flowchart TB
    subgraph Android
        am["android_main(app)"] --> ab["phone::begin: keep the activity,<br/>XDG_DATA_HOME, copy assets out"]
        ab --> ar["phiogy::run"] --> al["AndroidHost::run: poll loop"]
        al -->|first InitWindow| alaunch["launch: open the window"]
    end
    subgraph iOS
        im["main.m main()"] --> ip["phiogy_main"] --> ib["phone::begin: XDG_DATA_HOME"]
        ib --> ir["phiogy::run"] --> iu["IosHost::run: UIApplicationMain"]
        iu -->|didFinishLaunching| il["UIWindow + PhiView + CADisplayLink,<br/>then launch"]
    end
```
