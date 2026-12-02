# Phione: every screen, every step, who does what

Phione (Phi One) is the one account for Phiegg, Phiogy, Phipad, Phiber and Phisum. This page follows a person from the
first time an app asks them to sign in to the last time they sign out. It shows every screen they see, every letter
they get, and every screen an administrator uses. Each step says who does it.

The screens are drawn, not captured, because most of them are not built yet. Each one says whether it is
**built** (it runs today, maybe in another place or with other words), **half** (part of it runs) or **planned**. The
drawings come from [`doc/flow/screen.tsv`](doc/flow/screen.tsv) through [`doc/flow/draw.py`](doc/flow/draw.py). To
change a screen, change its rows and run `python doc/flow/draw.py`. Noor Hale and `example.com` stand for any person.

The rest of the crate's papers: [ARCHITECTURE](ARCHITECTURE.md) (the modules), [PLAN](PLAN.md) (what comes in which
order), [SPECS](SPECS.md) (each requirement and where it stands), [TODO](TODO.md).

## Who does what

| Who | Is | Does |
| --- | --- | --- |
| **The person** | Anyone with an account, or making one | Picks an app, gives an email or a handle, types or pastes the code, asks to join, signs out |
| **The app** | Phiogy's window, the phone app, a web app (phiegg.com, phisum.com and the others) | Sends a person who is not signed in to the Phione sign-in, takes them back with a pass, keeps its own sign-in, reports a crash the next time it opens |
| **The Phione pages** | The one sign-in and the account's own pages (`one.phiogy.com`; today the kit's account window on phiogy.com) | Asks for the email or handle, the code or the password; makes the account; shows the places signed in |
| **Phiora** | The house server for accounts and records (puikit `app/phiora-server`) | Today it keeps accounts, passwords, sessions, codes, passes and who is in, and writes every letter. These move into Phione step by step ([PLAN](PLAN.md)) |
| **The Phione service** | This crate, running beside Phiora on the server | Sends every letter through the house mailbox, and keeps the apps' crash reports by day; later it will also handle codes and the way back to each app |
| **The mail server** | GoDaddy today (`smtpout.secureserver.net`, `hello@phiogy.com`); it can be changed | Takes the letter from Phione and delivers it |
| **The administrator** | An account in `PHI_ADMINS` (`hello.phiogy`) | Lets people in or refuses them, invites people, reads crashes, changes the mail server |
| **The operator** | Whoever runs the server (GitHub Actions once deploys run there) | Builds the image, puts the secrets in `.env`, starts `phione` |

## The whole flow

The numbers are the screens below.

```mermaid
flowchart TD
  gate["01 the app: Sign in to Phiogy"] -->|Continue with Phione| start["02 Phione: email or handle"]
  start -->|Send me a code| code["03 Phione: check your mail"]
  code -.->|Phione sends| letter["04 the letter with the code"]
  letter -.->|the person types or pastes it| code
  start -->|Use my password instead| password["06 Phione: password"]
  password -->|Forgot password?| forgot["07 Phione: forgot"]
  forgot -.->|a link by mail| reset["08 Phione: new password"]
  code -->|first time| new["05 Phione: welcome, name and handle"]
  code -->|known| inq{"is the person in?"}
  password --> inq
  reset --> inq
  new --> inq
  inq -->|not yet| ask["09 Phione: ask to join"]
  ask -.->|a request| admin["10 administrator: access"]
  admin -.->|Let in| inmail["11 the letter: you are in"]
  inmail --> start
  inq -->|in| back["12 Phione: taking you back"]
  back -->|a pass, once, two minutes| app["13 the app, signed in"]
  app --> account["14 Phione: your account, places signed in"]
  app -.->|it broke| crash["15 the app: closed by itself"]
  crash -.->|a report| crashes["16 administrator: crashes"]
  app --> out["18 sign out"]
  mailset["17 administrator: mail server"] -.->|every letter goes through it| letter
```

## 1. The first time: making an account

Noor has never signed in. Phiogy is for approved members, so Noor makes an account and asks to join. An administrator lets
Noor in, and Noor goes back to Phiogy.

| # | Who | Does | Screen | Today |
| --- | --- | --- | --- | --- |
| 1 | The app | Opens and finds nobody signed in. It covers the window and offers the one sign-in | 01 | **half**: Phiogy covers the window (`part/signin.rs`) and asks for the email and the code itself, the password below them |
| 2 | The person | Presses Continue with Phione. The browser opens the sign-in, with the app's name and the way back | 02 | **planned** (on the web the sign-in already goes to phiogy.com and back: `sign.mjs`) |
| 3 | The person | Types or pastes their email and presses Send me a code | 02 | **built** in Phiogy's window and the web's account window (its first tab); pasting on Android is still to come |
| 4 | Phiora, then Phione | Phiora finds the address (the email itself, or the one on that handle's account) and asks Phione; Phione makes a 6-digit code from the system's randomness, keeps it in memory only for 10 minutes, and mails it | 03, 04 | **built** (Phione `src/code.rs`, `data/code.tsv`; Phiora `src/code.mjs`, `POST /auth/code`) |
| 5 | The mail server | Delivers the letter to Noor's inbox | 04 | **built**; it needs the mailbox password on the server |
| 6 | The person | Types the code, or pastes it (on the phone too) | 03 | **built** for typing; the web field is `one-time-code`, so a phone offers the code from the letter; pasting in the Android window needs `gpui_mobile`'s `pasted` |
| 7 | Phione, then Phiora | Phione says the code is the one (it works once, five wrong tries end it); Phiora finds no account with that email, so the guest becomes one: the email confirmed, a handle made from it (`noor` from noor@example.com, a number after it when taken), no password until one is set | 05 | **built** (`POST /auth/code/take`, answered with `new: true`) |
| 8 | The person | Gives a name, and keeps the handle or changes it | 05 | **planned**: the account is made at once with the name and handle from the email; a page to change them is still to come |
| 9 | Phione | Asks how the person stands: in, asked, refused, or not yet. Someone invited by that email or handle is in at once | 09 | **built** in Phiora (`access.mjs`) |
| 10 | The person | Not yet in: writes a note and presses Ask to join | 09 | **built** at phiogy.com/download |
| 11 | The administrator | Sees the request on Access, then Let in, or Refused | 10 | **built** (the Phione Access page on the web) |
| 12 | Phiora, then Phione | Writes the "you are in" letter, and Phione sends it | 11 | **built** (`access.json` `mail`); it goes out once Phione runs on the server |
| 13 | The person | Signs in again from the letter's link or from the app. This time they are in | 02, 03 | as above |
| 14 | Phione | Makes a pass for that app (it works once, for two minutes) and sends the person back to the app's own address | 12 | **built** between web apps (`sign.mjs` pass and take); **planned** for the window and the phone |
| 15 | The app | Trades the pass with its own server for a sign-in on its own domain, and opens. A new Phiogy window takes the person through work sync once | 13 | **built** on the web; **planned** in the window |

```mermaid
sequenceDiagram
  actor P as The person
  participant A as The app
  participant O as Phione pages
  participant S as Phione service
  participant M as Mail server
  actor D as Administrator
  A->>O: Continue with Phione (app, way back)
  P->>O: email
  O->>S: a code for that email
  S->>M: the letter (04)
  M-->>P: the code in the inbox
  P->>O: the code
  O->>P: welcome: name and handle (05)
  P->>O: Make my account
  O->>P: not yet in: ask to join (09)
  P->>O: Ask to join, with a note
  O-->>D: a request on Access (10)
  D->>O: Let in
  S->>M: you are in (11)
  M-->>P: the letter
  P->>O: signs in again
  O-->>A: back with a pass (12)
  A->>O: the pass traded for a sign-in
  A->>P: signed in (13)
```

## 2. Coming back: signing in by a code

| # | Who | Does | Screen | Today |
| --- | --- | --- | --- | --- |
| 1 | The app | Asks for the sign-in (a new machine, or after signing out) | 01 | as in 1 |
| 2 | The person | Gives an email or a handle | 02 | **built** |
| 3 | Phiora, then Phione | Sends the code to the email on that account. To a handle it says only "if that account has an address, a code is on its way", so it never shows a stranger's email, nor whether the handle has one | 03, 04 | **built** |
| 4 | The person | Types or pastes the code | 03 | **built** |
| 5 | Phione | Takes the code once; five wrong tries end it. An address waits 45 seconds between codes and gets at most six an hour; one place may ask Phiora twelve times in 15 minutes | 03 | **built** (`data/code.tsv`, Phiora's `data/code.json`) |
| 6 | Phione, then the app | Back with a pass, signed in | 12, 13 | as in 1 |

A handle was hard to type on the phone (`hello.phiogy` was refused) and the phone could not paste. The code fixes both:
the email keyboard, a Paste button beside the field, and a code the phone can paste from the letter.

## 3. With a password, and a forgotten one

| # | Who | Does | Screen | Today |
| --- | --- | --- | --- | --- |
| 1 | The person | Chooses Use my password instead, then gives an email or handle and the password | 06 | **built** in Phiora (`POST /auth/signin`, which takes an email or a handle) and the web window; Phiogy's window asks for a handle, though an email works there too |
| 2 | Phione | Checks the password. Wrong ones wait a few minutes after a few tries | 06 | **built** in Phiora |
| 3 | The person | Forgot it: Forgot password?, then their email or handle | 07 | **built** on the web (`POST /auth/forgot`) |
| 4 | Phione | Says the same thing whether or not the account exists. If it has an email, it sends a link that works once for 30 minutes | 07 | **built**; the link reaches the inbox once Phione runs on the server |
| 5 | The person | Opens the link and chooses a new password | 08 | **built** on the web (`POST /auth/reset`) |
| 6 | Phione | Signs out every other place, signs in here, and the email counts as confirmed | 08 | **built** |

## 4. From another app or another domain

Each domain keeps its own sign-in, so one sign-in is handed along, never shared. A pass is made only for the address of
one of the house's own apps (Phiora's `PHI_ORIGINS`), and taken only from a page at that address, so a link cannot send
a pass to someone else.

| # | Who | Does | Screen | Today |
| --- | --- | --- | --- | --- |
| 1 | The app (say phisum.com) | Sends the person to the sign-in with `back=` where they were | 02 | **built** on the web: `phi-kit/src/signin.tsx`, `?back=` |
| 2 | Phiora (Phione later) | Checks that `back` is one of the apps' own addresses, and binds the pass to it; the kit goes back only to an app of its registry | - | **built** (puikit `sign.mjs`, `signin.tsx`; `test/sign.test.mjs`) |
| 3 | Phione | Already signed in? It skips 02 and 03 and goes straight to the pass | 12 | **built** |
| 4 | The app | Trades the pass at its own `/api/auth/sign/take`, from its own page: a pass taken from another app's page is refused | 13 | **built** |
| 5 | The window and the phone | Take the pass through an address of their own (`phiogy://sign?pass=`), or through a door on this machine that the window opens for one sign-in | 12, 13 | **planned** |

```mermaid
sequenceDiagram
  participant App as phisum.com
  participant One as Phione (one.phiogy.com)
  participant Api as phisum.com/api
  App->>One: /sign?app=phisum&back=/where-they-were
  One->>One: is "back" one of phisum's own?
  One-->>App: /where-they-were?phi_pass=... (once, two minutes)
  App->>Api: POST /auth/sign/take {pass}
  Api-->>App: Noor, signed in on phisum.com
```

## 5. Places signed in, and signing out

| # | Who | Does | Screen | Today |
| --- | --- | --- | --- | --- |
| 1 | The person | Opens their account and sees every place signed in as them: the browser or app, and when it was last used | 14 | **built** on the web (`GET /auth/session`); Phiogy's window counts them |
| 2 | The person | Signs out one place, or every place but this one | 14 | **built** (`POST /auth/session/revoke`) |
| 3 | The app | The next time it asks the server and finds it is signed out, it shows 01 again | 01 | **built** on the web |
| 4 | The person | Signs out here. Their rooms and messages stay with the account | 18 | **built** (`POST /auth/logout`) |

## 6. When an app crashes

| # | Who | Does | Screen | Today |
| --- | --- | --- | --- | --- |
| 1 | The app | Keeps its last 64 steps as it runs: each page, host or modal it goes to, never what was typed or copied | - | **built** for every appkit app (`PCrash::deed`, from `PWindow::apply`) |
| 2 | The app | When it breaks (a Rust panic), it writes a report in its own folder: the app, its version, the system, what broke and where, the steps and the trace | - | **built** (`PCrash::begin`); a crash outside Rust (the GPU driver, the system killing it) writes nothing yet |
| 3 | The app | The next time it opens, it sends each waiting report to Phiora on a thread of its own, and keeps each one sent in `crash/sent` | 15 | **built** in Phiogy (`src/crash.rs`); saying so on screen 15 is **planned** |
| 4 | Phiora | Adds who was signed in (a guest too) and from where (the app's own `who` is not believed), at most 20 an hour from one place, and hands it to Phione with its word | - | **built** (`src/crash.mjs`, `POST /crash`); without Phione set it keeps them itself in `<data>/crash` |
| 5 | Phione | Keeps only the words `data/crash.tsv` names, each cut to its most, one file a day, never more than a day's limit | 16 | **built** (`src/crash.rs`, `tests/crash.rs`) |
| 6 | The administrator | Reads a day's crashes, the newest first: `GET /api/crash?day=` (administrators only) or `phione --crash [day]` on the server | 16 | **half**: read through Phiora and on the server; the page is **planned** |

## 7. The administrator

| # | Who | Does | Screen | Today |
| --- | --- | --- | --- | --- |
| 1 | The administrator | Lets people in, refuses them, invites them by email or handle | 10 | **built** (`/access/people`, `/access/decide`, `/access/invite`) |
| 2 | The administrator | Reads crashes by day | 16 | **half**: `GET /api/crash?day=` and `phione --crash`; the page is planned |
| 3 | The administrator | Changes the mail server when the provider changes: server, port, security, mailbox, password | 17 | **half**: Phione's `PUT /set/mail` is built (within `data/change.tsv`, tried before it is kept, the old one kept beside it); its page is planned |

## 8. Setting up the server (the operator)

This happens once, then again only when a secret changes. Nobody types a secret into a chat or a page; it goes in
`.env` on the server.

| # | Who | Does | Today |
| --- | --- | --- | --- |
| 1 | The operator | Builds the image from phikit's root: `docker build -f crates/phione/Dockerfile -t phione .` | **built** |
| 2 | The operator | In `app/.env`: `PHI_MAIL_WEBHOOK=http://127.0.0.1:4320/mail`, a long `PHI_MAIL_KEY`, a long `PHI_MAIL_ADMIN_KEY`, `PHI_MAIL_USER=hello@phiogy.com` and the mailbox's `PHI_MAIL_PASS` | **built** (`.env.example`) |
| 3 | The operator | `docker compose up -d phiora phione` | **built** |
| 4 | The operator | `docker compose exec phione phione --check`, then `phione --mail <their own address>` to see a letter arrive | **built** |

## The screens

| | |
| --- | --- |
| ![01](doc/flow/01-app-gate.svg) | ![02](doc/flow/02-one-start.svg) |
| **01 The app asks for the sign-in.** The window is covered until someone signs in. *Half: Phiogy asks for the email and the code itself, not on a Phione page yet.* | **02 Phione: email or handle.** One field, with Paste beside it, and a code by default. *Half: built in Phiogy's window and the web's account window; the Paste button and the Phione page are to come.* |
| ![03](doc/flow/03-one-code.svg) | ![04](doc/flow/04-mail-code.svg) |
| **03 Check your mail.** Six boxes, pasting allowed, another code after 45 seconds. *Half: one field for the code, with Send another.* | **04 The letter with the code.** From hello@phiogy.com, sent by Phione: the box of light with Phiogy's mark, the code in the middle. *Built.* |
| ![05](doc/flow/05-one-new.svg) | ![06](doc/flow/06-one-password.svg) |
| **05 Welcome.** Only the first time: a name, and a handle suggested from the email. *Half: the account is made with both from the email; changing them here is to come.* | **06 With a password.** Email or handle and the password. *Built (the web's account window).* |
| ![07](doc/flow/07-one-forgot.svg) | ![07](doc/flow/07-mail-reset.svg) |
| **07 Forgot your password.** The same answer whether or not the account exists. *Built.* | **07 The letter with the link.** From hello@phiogy.com, in the same box of light as every letter. *Built.* |
| ![08](doc/flow/08-one-reset.svg) | ![09](doc/flow/09-one-ask.svg) |
| **08 A new password.** It signs out every other place. *Built.* | **09 Ask to join.** For a person not yet in; an invitation lets them in at once. *Built (phiogy.com/download).* |
| ![10](doc/flow/10-admin-access.svg) | ![11](doc/flow/11-mail-in.svg) |
| **10 Access (administrator).** Requests, decisions, invitations. *Built.* | **11 The letter: you are in.** In the same look, one button. *Built.* |
| ![12](doc/flow/12-one-back.svg) | ![13](doc/flow/13-app-in.svg) |
| **12 Taking you back.** A pass that works once, for two minutes. *Built on the web, planned for the window and the phone.* | **13 The app, signed in.** Work sync the first time. *Built.* |
| ![14](doc/flow/14-one-account.svg) | ![15](doc/flow/15-app-crash.svg) |
| **14 Your account.** Every place signed in; sign out one or all the others. *Built on the web.* | **15 Closed by itself.** The next time it opens, the app says a report was sent. *Half: the report is sent; the notice is planned.* |
| ![16](doc/flow/16-admin-crash.svg) | ![17](doc/flow/17-admin-mail.svg) |
| **16 Crashes (administrator).** By day and by app, with the last steps. *Half: kept and read by day; the page is planned.* | **17 Mail (administrator).** The mail server, changed within limits, tried before it is kept. *Half: the route is built, the page is planned.* |
| ![18](doc/flow/18-one-out.svg) |  |
| **18 Sign out.** *Built.* |  |

## The letters

The house sends eight letters, every one in the same box: the sign-in code, confirm your address, a new password,
password changed, an invitation to join, you are in, a work machine's code, and Phione's own letter to see mail arrive
(Phione's own letter goes only to the house; the other seven go to people).

Every letter is a box of four layers of light, one inside the other as a lamp's lens is: the deep frame with the app's
mark, two rims each lighter than the one round it, and the core, near white, where the words are. It reads like a
sign-in letter people know: a title, "Hello,", why it came, the code in the middle with its name above it and how long
it lasts below (or one button), and what to do if it was not you.

A letter wears a theme from the drawer, the app's own unless it names another, and its four layers are shades of that
theme's one colour only, never another colour. The frame is `data/letter/letter.html`, the middle a part of
`part.tsv`, the words `word.tsv`, who it is from `brand.tsv`, the themes `theme.tsv` (written from phi-kit's
`theme.json` by `doc/letter/theme.py`) and how a colour becomes the layers `shade.tsv`. `python doc/letter/draw.py
phiogy all <folder>` writes every letter in every theme to look at. *Built: Phione sends every letter in two parts, the
words alone and the look, both from the same rows of `word.tsv` (`src/look.rs`); Phiora names each letter it hands
Phione (`look` and `values`) and sends password changed and the invitation where they happen. The mark, its dark twin
for light themes and the face are served from `phiegg.com/cdn/mail/`.*

## What is left, in order

1. **On the server** (the operator): the image and `.env`, so letters really go out (section 8).
2. **code**: the welcome page that changes the name and handle (05), and Phione's own sign-in page (02, 03); the codes themselves are built.
3. **paste**: Paste on Android (`gpui_mobile`'s `pasted` and `copy`) and the email keyboard on the field.
4. **crash**: the notice on screen 15 and the crashes page (16); the steps, the report and keeping it are built.
5. **sign**: the way back into the window and the phone (12); the way back on the web is checked against the apps' own addresses.
6. **pages**: the account, access and mail pages in Phione itself, on appkit, for the desktop and the phone (14, 10, 17).
