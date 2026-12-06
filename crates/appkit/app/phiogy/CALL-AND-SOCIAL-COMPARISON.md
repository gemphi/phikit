# Phiogy vs Teams - calls and people

The three reference captures are Microsoft Teams in a live meeting: the
**Participants** panel, the **Meeting chat** panel, and the **More -> View**
menu. They are the target for our call and social screens. This sheet maps
each reference surface to our screen, says where it comes from (code or
data), and marks status. Tick each row once you have signed it off.

Status key: **done** shipped and reachable - **partial** built, gaps noted -
**data** the screen is data-driven (no per-feature view code) - **code** still
a bespoke view, to move onto the data engine - **todo** not built.

---

## 1. Participants  (reference 42)

Teams: a right drawer titled Participants - a "Type a name" search, a Share
invite button, then "In this meeting (1)" with each person, their role, and a
mic icon at the end of the line.

| Teams element | Our screen | From | Status |
|---|---|---|---|
| Participants drawer | Room column `aside` (part/present.rs), tab Members | `form.tsv` aside + `aside.member` | data - partial |
| Who is in the call, with voice level | `aside.call` / `aside.watch` rows, bar at line end | `listing.tsv` aside.call (level col) | data - done |
| "Type a name" search | People space field | `form.tsv` people + `people.find` | data - done |
| Share invite | Host/room invite | present.rs `aside.do` band | code - partial |
| Role (Organizer) + mic at end | Per-row note + level bar | kit `rows` block | data - done |

Notes: our participants live in the room's side column, not a modal drawer -
on the phone it is a tab, same data. The per-line mic level is already a data
column (`level`); the role goes in the line's note. Gap: an explicit "invite"
action on the participants list (today invite is on the host).

- [ ] Signed off

---

## 2. Meeting chat  (reference 43)

Teams: a right drawer titled Meeting chat - a dated timeline of system lines
(joined, named the meeting, meeting started) and messages, then a composer
with emoji, attach, image, +, and send.

| Teams element | Our screen | From | Status |
|---|---|---|---|
| Chat timeline in call | Room stream (part/room.rs, stream.rs) | room data + live board | code - done |
| Dated system lines | Day dividers + join/leave lines | stream.rs | code - done |
| Message composer | Footer: Message field + post-picture + send | `act.tsv` send / post | data controls - done |
| Emoji / attach / image / + | Post picture (`room.post`); emoji/attach pending | `act.tsv` post | partial |
| Send | send control | `act.tsv` send | done |

Notes: our chat is the room itself, so the "meeting chat" is just the room
stream shown beside the call - no separate surface needed. Gap vs Teams: an
emoji picker and a generic attach (we have post-picture only). Pmoji picker is
tracked separately.

- [ ] Signed off

---

## 3. Call controls and View  (reference 44)

Teams: the top call bar (Mic, Camera, Share, React, Chat, People, Record,
More, Leave) and the More menu - View (Gallery / Speaker / Large gallery),
Full screen, Show gallery on right, Gallery size, Turn off other videos, Show
videos first, plus Captions, RTT, Join info, Settings.

| Teams element | Our screen | From | Status |
|---|---|---|---|
| Mic / Camera / Share / End bar | Call buttons row (part/call.rs) | `act.tsv` call block | code - done |
| Gallery vs Speaker (focus) | `focus` / `unfocus` on a tile | `act.tsv` focus | code - done |
| Who to watch while sharing | `watch` / `along` / `every` menus | `act.tsv` watch, call/menu.rs | code - done |
| Mute a single caller | `hear` / tile `more` | `act.tsv` hear | code - done |
| Device choices (arrows) | `pick` arrow on voice/cam/screen | `act.tsv` pick + `pick.tsv` | code - done |
| React | - | - | todo |
| Record | - | - | todo |
| Captions / RTT | - | - | todo |

Notes: our call controls are richer than Teams' basic set (per-tile focus,
per-caller mute, watch-along while sharing) and already carry the pick-menus
for device choice. All of `call.rs` is still **bespoke code** - it is the main
candidate to move onto the data engine next, so the controls become `act.tsv`
rows like every other toolbar. Missing features: React, Record, live Captions.

- [ ] Signed off

---

## 4. Friends and People  (our social spaces)

Not a Teams meeting surface, but the social half of the same request.

| Screen | What it is | From | Status |
|---|---|---|---|
| People | Find or start a conversation: search, rows, count | `form.tsv` people + `social.rs` | **data - done (this session)** |
| Friends - Here now | Friends who are online, write / remove | friend.rs | code - done |
| Friends - All | Every friend | friend.rs | code - done |
| Friends - Pending | Requests in and out, accept / decline / cancel | friend.rs | code - done |
| Friends - Add | Search everyone, ask | friend.rs | code - done |

Notes: **People and Friends are both data now** - a thin host
(`part/social.rs`) supplies rows and handles a press, the layout is
`form.tsv`. The kit's `rows` block draws the per-line action buttons (accept /
decline / ask / part), so Friends' tabs and actions are data too. The table
above and the rollup below still describe Friends as it was before that move;
the form version is not rendered yet. `part/friend.rs` is left on disk, no
longer compiled.

- [ ] Signed off

---

## Rollup

| Area | Done | Data-driven | Gaps |
|---|---|---|---|
| Participants | partial | yes | invite on list |
| Meeting chat | yes | controls only | emoji picker, attach |
| Call controls | yes (richer) | no - bespoke | React, Record, Captions |
| People | yes | **yes** | - |
| Friends | yes | no - bespoke | move to data (needs kit row-deeds) |

Next build steps, in order:
1. Kit: per-line action buttons in the `rows` block (additive, all apps gain it).
2. Friends onto the data engine (tabs + per-line actions as data).
3. Call controls onto `act.tsv` (the bespoke `call.rs` toolbar becomes data).
4. Feature gaps: React, Record, Captions; emoji picker and generic attach.
