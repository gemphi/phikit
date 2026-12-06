# Phiogy mobile - features, flows & sign-off

What is on the phone, screen by screen: how each screen is reached, what it
does, whether it works on mobile today, and a box for you to sign off each.
This is the mobile view of the full journey in [FLOW.md](FLOW.md) (72 steps);
numbers in the Step column point back there.

**How to read it**

- **Status** - `done` works and is reachable on the phone; `built` the code
  and screen exist but nothing in the phone's footer or menus links to it yet
  (a wiring gap, not a build gap); `partial` works but a piece is missing;
  `todo` not built. `look` means the look-and-feel agent owns it, not this
  shell.
- **Sign-off** - tick `[x]` when you approve that row on the phone. Leave `[ ]`
  to send it back.

**Social is now wired in (this session).** `friend.rs`, `bond.rs`, `present.rs`,
`crowd.rs`, `person/` and the `friend` / `people` spaces were all built but had
no home in the phone nav. **Direct**, the rail's first row (`activity.tsv`),
now opens Friends: the here-now / all / pending / add page (presence is the
"Here now" tab; Add is the search for somebody new). Friends and People are
both the kit's forms now (`part/social.rs`, `data/form.tsv`), with the steps
at a line's end (accept, decline, ask, remove) as data. Friends was rendered
while it was still its own view; the form version is not rendered yet, and
no row links to the People page on its own - both to confirm on the phone.

---

## Progress at a glance

| Area | Where it stands |
|---|---|
| Rooms & messages (read, write, answer, like, pin, search, post) | **done** |
| Hosts / servers (join, make, open, channels, members) | **done** |
| Shop, bag, wallet, things | **done** |
| Calls & voice (begin, join, tiles, screens, voice rooms) | **done** (camera never run on this machine) |
| Pictures & the viewer (open, mark, share/save) | **done** |
| Account, profile, sessions | **done** (needs Phiora for sign-in) |
| The mobile shell - footer, mode, secondary menus | **done this session** |
| Social - friends, people, presence | **done this session** - wired into Chat (here now / all / pending / add) |
| Feed (short-video + like/comment/save/share rail) | **todo** - no surface yet |
| Scheduled casts / events | **todo** - calls are ad-hoc |
| Mobile media picker (gallery) | **todo** - desktop uses a file prompt |
| Welcome + passwordless tabbed auth screens | **todo** - today jumps to sign-in |
| Sliding overlays + Back, directional slides, beak bubbles | **partial / todo** (shell polish) |
| Look, gradients, one-shade band, pills | **the look-and-feel agent's** (applied) |
| Clubs, roles, NFTs, notifications | **no reference** - from Phiegg's own concepts |

### Open build list (ranked)

1. ~~Wire the built social screens into the footer~~ **DONE this session** -
   Friends & People added to the Chat secondary (`menu.tsv`); Friends shows
   here-now / all / pending / add, verified in render.
2. **Mobile media picker** - the Android gallery picker (ACTION_PICK_IMAGES) so
   sharing a photo works on a phone, not only the desk.
3. **Feed surface** - the vertical short-video feed with the interaction rail.
4. **Scheduled casts / events** - date/time, video, approval, hosted-by.
5. **Welcome + passwordless tabbed auth** - Phone \| Email, one field, no
   passwords; invite / approved-request entry.
6. **Shell polish** - sliding overlays with Back, directional slide-per-action,
   beak-corner chat bubbles. (Gradients/band are the look agent's.)

---

## The phone's shape

A single column. A caption across the top (Phiogy's mark, name, the window
buttons). A body. An always-visible footer under the thumb: **Home, Chat, Menu,
Shop, and You** at the end. A primary icon changes what the footer shows beside
it (the secondary menu as an overlay), it does not swap the whole page.

- Mark: `muse` turns off the web's hide-away drawer (`activity.drawer 0`) so the
  footer is always on screen. Verified in render.
- Gradients / band / one-shade light: **applied** by the look-and-feel agent
  ([match-discord-s-feature](#local_b80b749e-f571-4e5e-97b0-d4f841c4e33c)). Not
  this shell's work.

```mermaid
graph LR
    cap["Caption: mark, name, window buttons"]
    body["Body (one screen at a time)"]
    foot["Footer: Home | Chat | Menu | Shop ........ You"]
    foot --> home["Home -> Start room"]
    foot --> chat["Chat -> Direct (DMs)"]
    foot --> menu["Menu -> secondary: Hosts, Library, Appearance, You"]
    foot --> shop["Shop -> Shops"]
    foot --> you["You -> Profile / Account"]
    chat -.->|not linked yet| friends["Friends / People / presence (built)"]
```

---

## Mobile journeys

The end-to-end paths, screen to screen. Dashed = not built / not linked yet.

**Getting in** (auth diverges: passwordless, invite/approval)

```mermaid
graph LR
    w["Welcome<br/>Register / Log In"] -.-> a["Phone | Email<br/>one field"]
    a -.-> n["Your name"]
    n -.-> v["Verify"]
    v -.-> h["Home<br/>Start room"]
    w -.-> li["Log in"] -.-> h
    classDef todo stroke-dasharray:4;
    class w,a,n,v,li todo;
```

**Day to day & social**

```mermaid
graph LR
    h["Home<br/>Start room"] --> c["Chat<br/>DMs"]
    c -.->|wire| fr["Friends<br/>here now / requests"]
    c -.->|wire| pe["People<br/>find somebody"]
    h --> card["Person card"] --> prof["Profile"]
    h -.->|wire| pres["Presence<br/>who's online"]
    h --> y["You<br/>profile / account"]
    classDef todo stroke-dasharray:4;
    class fr,pe,pres todo;
```

**Hosts, content & shop**

```mermaid
graph LR
    m["Menu"] --> ho["Hosts"] --> host["A host<br/>channels, members"]
    host --> rm["A channel / room"]
    host -.-> feed["Feed<br/>clips, shorts"]
    s["Shop"] --> thing["A thing"] --> bag["Bag"] --> coins["Wallet / coins"]
    m --> lib["Library<br/>clubs, things"]
    classDef todo stroke-dasharray:4;
    class feed todo;
```

**Calls & casts** *(inside a room)*

```mermaid
graph LR
    rm["A room"] --> call["Call / video<br/>tiles, screens"]
    rm --> voice["Voice room"]
    rm -.-> cast["Scheduled cast<br/>date, guests, approval"]
    classDef todo stroke-dasharray:4;
    class cast todo;
```

---

## 1. Welcome (first run, sign-in, standing)

How a person gets in before they see a room.

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| 36 | Sign in - handle + password, drawn as marks, gone after; Phiora's refusal in its words | signin | Account / first run | partial (only a refusal tried; no account to sign into) | [ ] |
| - | Passwordless tabbed auth (Phone \| Email, one field, Next, Back) | signin | first run | todo (today it is handle+password) | [ ] |
| - | Standing - signed in but not let in: where you stand, nothing behind it | standing | after sign-in | done | [ ] |
| - | Guest - not signed in meets the sign-in first | signin | open | done | [ ] |
| 16 | Opens the same with or without Phiora (its own files when Phiora is quiet) | - | open | done | [ ] |

## 2. Home - Start room & content

The room you begin in, and reading / writing in it.

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| 1 | Opens on the room I begin in | room | Home | done | [ ] |
| 5 | Start - back to the room I begin in | room | Home / each menu | done | [ ] |
| 12 | Read what was said - days, who & when, marks, pictures; opens at the foot | room | Home | done | [ ] |
| 20 | Say something - the field sends with Enter; empty again | talk | Home | done | [ ] |
| 21 | Answer, like, pin a message | talk | Home | done | [ ] |
| 22 | Search a room; see what is pinned | search | Home | done | [ ] |
| 33 | Post a picture from this disk | room | Home | done (disk only; web can't open it) | [ ] |
| 10 | Status line - where the line is and its limits | status | Home (foot) | done | [ ] |

## 3. Chat - Direct messages & Social *(the gap)*

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| - | Chat footer icon -> direct list | direct | footer: Chat | done | [ ] |
| 28 | Begin a conversation with anybody (search, opens a room named after them) | friend | Chat | built (reachable via direct; confirm on phone) | [ ] |
| 27 | **Friends** - here now, all, requests (accept/decline/withdraw), add new | friend | **Chat -> Friends** | **done this session** | [ ] |
| - | **People** - find somebody | people | **Chat -> People** | **done this session** | [ ] |
| - | **Presence** - who is online now | present / crowd | **Friends -> Here now tab** | **done this session** | [ ] |
| 24 | Who somebody is - card from a face/name, then their profile beside the room | person | Home / Chat | done | [ ] |
| 34 | Mute somebody - their words kept out until unmute | person | profile | done | [ ] |
| - | Bonds (follow / friend from a profile) | bond | profile | partial (friends have a page; add-from-profile is todo) | [ ] |
| 60 | Read a profile as Phiegg's card (picture, handle, links, spaces, bio, tags) | person | card -> profile | done | [ ] |

## 4. Host (servers / venues) & content

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| 4 | Hosts - every place, members, how many here, rooms; a press opens its first room | venue | Menu -> Hosts | done | [ ] |
| 25 | Join a host - it stands in my rail; Leave takes it out | venue | Hosts | done | [ ] |
| 26 | Make a host from a template | venue | Hosts | done | [ ] |
| 52c | A host opened - its channels + the host beside its room (Info, Rooms, Members, Rules) | host | open a host | done | [ ] |
| 57 | A host as Discord shows a server - categories, channels, sub-channels | host | open a host | done | [ ] |
| 3 | Go to another room (press a room in the menu) | room | Chat / Hosts | done | [ ] |
| 44 | The hosts I am in stand in the bar, each with its mark | activity | footer | done | [ ] |

## 5. Shop & content

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| 29 | Shops - every shop, searched; Open puts it in my rail | shop | footer: Shop | done | [ ] |
| 30 | A page of a shop - things in a grid; add to bag; a thing has its own page | shop | Shop | done | [ ] |
| 52 | A thing's page - picture & views, Info/Stats/Trail/Owners/Related | thing | a thing | done | [ ] |
| 31 | Pay for my bag from the wallet | shop | bag | done | [ ] |
| 35 | Wear a theme - swatch, bought, worn and taken off | shop | themes | done (look-worn; `look` agent owns the look) | [ ] |
| 42 | Numbers (wallet, sums, counts) on their own ground | - | wallet / bag | done | [ ] |

## 6. User (You - profile & account)

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| - | You icon at the footer's end -> profile | profile | footer: You | done | [ ] |
| 7 | Profile - what is true now (line, rooms, calls, hosts, look) | profile | You / Menu | done | [ ] |
| 32 | Account - who I am, wallet coin by coin, the look, profile | account | Menu -> Account | done | [ ] |
| 37 | Sessions - signed in as me; sign others out; take my data out | account | Account | done (needs Phiora) | [ ] |
| - | Profile hover card vs in-call profile (slides from the right) | person | - | partial (hover done; slide-from-right todo) | [ ] |

## 7. Menu (secondary) & content

The Menu primary opens a secondary list; a press changes the content, not the page.

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| - | Menu -> Start, Hosts, Library | menu | footer: Menu | done | [ ] |
| 54 | Appearance - eight+ looks (Light, Dark, Glass, Liquid, Plain, Silver...) | menu | Menu -> Appearance | done (`look` agent owns the looks) | [ ] |
| 6 | The look & room are kept and chosen again next open | - | - | done | [ ] |
| 48-56 | Library - tree + items, shapes, models, Once City, Phiegg collections | library | Menu -> Library | done (desktop-shaped; phone layout to confirm) | [ ] |

## 8. Calls & voice *(inside a room)*

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| 11 | Begin a call from a room's title; Mute; End | join | a room | done | [ ] |
| 38 | In a call - tiles, camera, share a screen; folds in a hand | call | a call | done (camera never run on this machine) | [ ] |
| 39 | Join a call somebody began (title says who's calling) | join | a room | done | [ ] |
| 41 | A voice room - who's in it, Join/Leave/Mute/Sound | voice | a voice room | done | [ ] |
| 43 | A voice room kept at the menu's foot while I look elsewhere | voice | every menu | partial (not on menus with no rooms) | [ ] |
| 68-71 | Watch several screens; hide no-camera; mute-here; pick device | watch | a call | done (device pick = todo) | [ ] |

## 9. Pictures & the viewer

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| 15 | A posted picture opens in the viewer over the whole window | viewer | a picture | done | [ ] |
| 17-19 | Viewer controls; larger & whole; share / save / open | viewer | viewer | done | [ ] |
| 55 | Mark a picture - sketch, text, undo/redo, save | viewer | library picture | done | [ ] |

## 10. The mobile shell itself

| Step | Feature | Screen | Reach on mobile | Status | Sign-off |
|---|---|---|---|---|---|
| 8 | Below 720 wide it is the phone layout | frame | - | done | [ ] |
| - | Always-visible footer (Home/Chat/Menu/Shop + You) | activity | - | **done (this session)** | [ ] |
| - | Primary icon changes the secondary, not the whole page | activity | - | done | [ ] |
| - | Sliding overlays with a Back button (profile right, input bottom, search top) | panel | - | partial (drawer-right & sheet-bottom animate; Back + search-from-top todo) | [ ] |
| - | Directional slide per action (animation-direction as data) | - | - | todo | [ ] |
| - | Beak-corner chat bubbles (own right, others left) | room | - | todo | [ ] |
| - | Edge-seamless band, one-shade gradients, pills on tiles | look | - | **look agent** (applied) | [ ] |
| 72 | Runs on a real phone (Android / iOS) | - | - | todo (never opened on a phone) | [ ] |

---

## Reference screens (your Downloads)

From `C:\Users\phiac\Downloads\references-phogy` (47 files) - mostly Discord
mobile captures used as the target, with WhatsApp shots for calls/channels/feeds.
Phiogy traces in them: the blue monkey mascot in the server rail, a server named
**Phiegg**, email `bata@graphigem.com`, user `gemphi16`, an **Orbs** balance.
Each row maps a provided screen to Phiogy's status.

### 11. Auth funnel *(reference: Discord's 11-screen signup)*

Phiogy's own rule is **passwordless** (Phione, one field, no passwords) and
**invite / approved-request** entry (not open register), so the Discord funnel
is a reference for *screen shape*, not the flow. Password/age/CAPTCHA steps do
not apply.

| Reference screen | Phiogy screen | Status | Sign-off |
|---|---|---|---|
| Welcome splash (Register / Log In) | welcome | todo (today jumps to sign-in) | [ ] |
| Phone \| Email tabs, one field, Next | signin (tabbed, passwordless) | todo | [ ] |
| "What's your name?" display name | signin | todo | [ ] |
| Username + password (strength) | - | N/A - Phiogy has no passwords | [ ] |
| Age / consent; "Are you human?" | - | N/A - invite/approval model | [ ] |
| Verify by email + the email | signin | todo | [ ] |
| "Email Verified! Continue" | signin | todo | [ ] |

### 12. Host (server) lifecycle *(reference: Discord servers)*

| Reference screen | Phiogy screen | Status | Sign-off |
|---|---|---|---|
| Servers tab empty - Join / Create | venue (Hosts) | done | [ ] |
| Create server - templates | venue (make a host, step 26) | done | [ ] |
| Name + icon ("Phiegg") | venue | done | [ ] |
| First #general channel | room | done | [ ] |
| Channel detail tabs: Members / Media / Pins / Threads / Links | host (Info/Rooms/Members/Rules) | partial (Media/Threads/Links tabs missing) | [ ] |
| "Finish setting up your server" checklist | - | todo | [ ] |

### 13. Feeds & channels *(reference: WhatsApp channels, YouTube shorts)*

| Reference screen | Phiogy screen | Status | Sign-off |
|---|---|---|---|
| Channel directory / Explore + Follow | search (Hosts/Worlds/Clubs/Shows, step 58) | partial | [ ] |
| Channel search | search | done | [ ] |
| Channel profile + settings (followers, Report) | host | partial | [ ] |
| Content channel (#clips-and-highlights) | room | done | [ ] |
| Vertical short-video feed + like/comment/save/share rail | feed | **todo (no feed surface)** | [ ] |

### 14. Sharing & media *(reference: Discord/Android/WhatsApp pickers)*

| Reference screen | Phiogy screen | Status | Sign-off |
|---|---|---|---|
| "Allow access to photos & videos" | (mobile permission) | partial (perms were groundwork) | [ ] |
| Gallery / album picker (Recents, Camera, Videos...) | media picker | **todo on phone** (desktop uses a file prompt; Android needs ACTION_PICK_IMAGES) | [ ] |
| "Open with" share-target sheet | share | todo | [ ] |

### 15. Calls & casts *(reference: WhatsApp video + events)*

| Reference screen | Phiogy screen | Status | Sign-off |
|---|---|---|---|
| Active 1:1 / group video call, waiting room, share link | call | done | [ ] |
| Add people / guest search / invite via link | join / invite | partial | [ ] |
| "Create event" - scheduled call, date/time, video, approval, hosted by | cast / event | **todo (calls are ad-hoc, no scheduling)** | [ ] |

### 16. Coins, and concepts with no reference provided

| Concept | Where in Phiogy | In the references? | Status | Sign-off |
|---|---|---|---|---|
| Coins / wallet (Discord "Orbs" on the profile) | account / profile wallet | yes (Orbs on profile card) | done | [ ] |
| Clubs | Phiegg clubs in the Library (step 51) | no | built (library only; no mobile social surface) | [ ] |
| Roles / permissions | host roles in Info (step 52c) | no | partial | [ ] |
| NFTs / things ("pfts") | shop things / Phiegg items (step 52) | no | done (as things) | [ ] |
| Casts / shows | Acro Show / shows in search | no | partial (search lists Shows; no cast screen) | [ ] |
| Notifications centre | - | no | todo | [ ] |

---

### Screens as drawn today (desktop & hand)

Mobile/hand shots in [FLOW.md](FLOW.md): [a room](doc/hand.png),
[my rooms drawn out](doc/hand-guide.png), [the hosts](doc/hand-venue.png),
[a person](doc/hand-person.png), [the viewer](doc/hand-view.png). Desktop
equivalents for every screen are linked at the top of FLOW.md.

*Legend recap - done | built (not linked) | partial | todo | look (other agent).*
