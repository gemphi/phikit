# Work sync: steps and test report

Phiogy copies the chosen folders of each team design machine to the team's server, by itself. Nobody syncs by
hand. Each person goes through the steps once, consents and confirms, and then it runs. Only administrators
start, pause or force a sync, choose the folders, and read or download the files.

## What runs where

| Part | Where | What it does |
| --- | --- | --- |
| Phiora (server) | `puikit/app/phiora-server`, `localhost:4300` | Keeps the machines, the consent records, every version of every file, and a log |
| Phiogy (desktop) | `phikit/target/main-ui/quick/phiogy.exe` | Sign-in page, the Work sync steps, and the background sync |
| Phiegg (web, admin) | `localhost:3101/work` | The admin page: invite, watch, pause, resume, force a sync, choose folders, download |

Everything the server keeps is in one folder: `puikit/app/phiora-server/work-machines/`.

- `store/` holds every version of every file, by its content. A sync adds a version and never overwrites one.
- `<machine id>/latest/` holds each machine's files as they are now, in their own folders, so they can be
  opened or copied straight from the server.
- `<machine id>/manifest.json` lists the files and their versions. `log.jsonl` records what happened.

## Start the services

1. Start Phiora with the admins, the folder and the default synced folders:

   ```powershell
   cd C:\Users\phiac\Workspace\gemphi\puikit\app\phiora-server
   $env:PHI_ADMINS = 'noor.hale,hello.phiogy'
   $env:PHI_MACHINE_DIR = "$PWD\work-machines"
   # PHI_MACHINE_FOLDERS unset: Documents, Downloads and Videos
   node --disable-warning=ExperimentalWarning src/server.mjs
   ```

2. Start Phiegg: `cd puikit/app/phiegg; npm run dev` (it serves `localhost:3101`).
3. Start Phiogy: `phiogy.exe --local --phiora localhost:4300`, from the phikit folder.

## The demo, step by step (no codes)

There are no invitation codes and no steps for the worker. The worker signs in; the admin presses **Connect**
once, which is their consent; from then on the machine syncs its Documents, Downloads and Videos by itself.

1. **Start the services** as above. Leave `PHI_MACHINE_FOLDERS` unset: the folders are then Documents,
   Downloads and Videos.
2. **Admin, in the browser:** open `localhost:3101/work`, press **Sign in** at the top right, and sign in as
   `hello@phiogy.com` (password `hello@phiogy.com`).
3. **Worker, on Phiogy for Windows:** sign in with their own account. Phiogy joins the machine by itself and
   opens the **Work sync** drawer, which says what is synced and who reads it. Nothing is sent yet.
4. **Admin:** the machine appears on `/work` within a few seconds, with the worker's name, the machine's name
   and **Waiting to connect**. Press **Connect**. It now says **Syncing**.
5. **Admin:** press **Sync now** (or wait up to five minutes for its own scan). Within about 30 seconds the
   card shows the file count. Press **Open**: the folders, every file with a **Download** link, and the log
   (joined, connected by the admin, each download).
6. **Worker:** the drawer shows **Up to date**, the folders, the last sync and the machine. Their one button is
   **Withdraw my consent**, which stops it and tells the admins.

To skip step 4, the admin can name the person first: type their handle or email on `/work` and press
**Invite**. When that person signs in on Phiogy, their machine joins already connected and syncs at once.

## Test report: no codes, end to end (27 Nov 2026)

`node target/work_join_test.mjs` from phikit, against the running Phiora, with a test home's Documents,
Downloads and Videos: all 17 checks pass (a worker joins with no code and waits; nothing is taken before
Connect; the admin connects; four files arrive; the admin downloads each, byte for byte; a person invited by
handle joins already connected). `node --test test/machine.test.mjs` in phiora-server passes.

Then the real thing on this machine: Phiogy (debug build) signed in as Kai Moreau, its own background sync, a
test home's Documents, Downloads and Videos; in the browser the admin saw DESKTOP-KGBAEQV **Waiting to
connect**, pressed **Connect** and **Sync now**, and within 40 seconds saw its 4 files with Download links,
and the log. Phiogy's drawer said **Up to date**.

## Sign-up email

The account email templates are in `puikit/app/phiora-server/data/mail.json`.

- The file is read again for every email, so edits apply with no restart.
- Placeholders: `{app} {name} {email} {code} {link} {minutes} {hours}`.
- Sender: `Phiogy <hello@phiogy.com>`.
- The sign-up email carries a 6-digit code and a link. Either one confirms the address, once, within 24
  hours.
- No email is actually sent until a provider key is set (`RESEND_API_KEY`). Until then, emails are written
  to `phiora-server/.data/outbox.jsonl`.

## Test report: files pulled from a machine

Run on 27 Nov 2026 against the running Phiora at `localhost:4300`, with `node target/pull_test.mjs` from
phikit. The script is the admin and the worker over the real routes, and sends the files of
`C:\Users\phiac\PhiogyTest` the way Phiogy's agent does.

```
PASS  admin signs in as @hello.phiogy (admin=true)
PASS  admin invites a machine, code DVPU6PZK, folders PhiogyTest
PASS  worker consents and confirms: recording=true
PASS  machine beats; server says recording=true, folders=PhiogyTest
PASS  server asks for 3 of 3 files
PASS  uploaded PhiogyTest/brief.txt (23 bytes)
PASS  uploaded PhiogyTest/designs/logo-notes.txt (12 bytes)
PASS  uploaded PhiogyTest/designs/sample.bin (2048 bytes)
PASS  a second sync asks for nothing (no duplicates)
PASS  admin sees 3 files on the server
PASS  admin downloads PhiogyTest/brief.txt: same bytes as on the machine
PASS  admin downloads PhiogyTest/designs/logo-notes.txt: same bytes as on the machine
PASS  admin downloads PhiogyTest/designs/sample.bin: same bytes as on the machine
PASS  admin pauses recording
PASS  paused: the machine is refused
PASS  the worker cannot turn recording back on
PASS  admin resumes recording
PASS  admin forces a sync; the machine hears it on its next beat
ALL PASSED
```

The three files are on the server under `work-machines/m_26ed178341f0/latest/PhiogyTest/` (23, 12 and 2,048
bytes), and the log shows the consent, the listing, each download, and the pause and resume.

Automated tests that also pass:

- Phiora: `node --test test/machine.test.mjs`. This covers paths that climb out, versions, consent without
  confirmation, wrong and reused codes, a guest consenting, and non-admin access.
- Phiogy: `cargo test -p phiogy --lib test::work test::gate test::signin`. This covers the folder scan
  staying inside its folder and skipping temporary files, the four steps, nothing being set up when the
  server can't be reached, and the sign-in page not being dismissable.

## Not yet done

- **Agent test.** The test above sends files over the agent's routes from a script. The desktop's own
  background thread, started by pressing **Start syncing** in Phiogy, has not yet been watched pulling a
  folder. That is the next check.
- **Code entry.** Phiogy has no box to type the sign-up email code.
- **Shared sign-in.** One sign-in for every app is still being finished. Phiegg keeps its sign-in behind the
  avatar, and Phiegg guests can still browse.
- **Before real use:**
  - Turn off demo sign-in (`PHI_DEMO_LOGIN=0`), or anyone can sign in as a test member, admins included.
  - Set the real admin handles in `PHI_ADMINS`.
  - Set `PHI_MACHINE_FOLDERS` to `Videos,Downloads`.
  - Set a mail provider key.
- **Not committed.**
