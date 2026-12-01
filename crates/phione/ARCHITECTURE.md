# Phione - architecture

Phione (Phi One) is the one account every app signs in with, as Google One and an Apple Account are. Today it is a
service on the server; later the same crate carries the account's pages on the desktop and the phone (PLAN.md).
Solid boxes are built; dashed ones are planned.

## Today: the letters

```mermaid
flowchart LR
  app["Phiegg, Phiogy, Phipad, Phiber, Phisum<br/>(web, desktop, phone)"] -->|sign up, reset, invite| phiora["Phiora<br/>accounts and codes"]
  phiora -->|"POST /mail + word<br/>(PHI_MAIL_WEBHOOK)"| door["serve.rs<br/>Door: routes, the word"]
  door --> letter["letter.rs<br/>RFC 5322, base64 words"]
  door --> smtp["smtp.rs<br/>hello, TLS, sign in, send"]
  smtp --> tls["tls.rs<br/>system + Mozilla roots"]
  smtp -->|"465, TLS"| godaddy["smtpout.secureserver.net<br/>hello@phiogy.com"]
  godaddy --> inbox["the person's inbox"]
  admin["an administrator"] -->|"GET/PUT /set/mail + admin word"| door
  door --> change["change.rs<br/>limits, tried, kept"]
  change -->|"hello, sign in, goodbye"| smtp
  change -->|"mail.tsv, the one before kept"| volume["PHIONE_DATA"]
  set["set.rs<br/>data/*.tsv + server rows + secrets"] -.-> door
  set -.-> smtp
```

## Modules

| Module | Does one thing | Reads |
| --- | --- | --- |
| `set.rs` | Everything Phione is set up with: shipped tables, the server's own rows before them, secrets from the system; tables read through `phitable` (crates/phicore/table), not appkit | `data/*.tsv`, `PHIONE_DATA` |
| `serve.rs` | Listens, checks the word, answers the routes of `route.tsv` | `Set` |
| `letter.rs` | A letter written out as a mail server takes it; refuses anything that could add a header or an address | - |
| `smtp.rs` | Hands one letter to the mail server; a password only over a private wire | `Mail` |
| `tls.rs` | TLS to the mail server, trusting the system's roots and Mozilla's | - |
| `change.rs` | The mail server changed while it runs: only the rows `change.tsv` allows, within its ports, security and wait; never this machine or a bare address; tried, then kept with the file before | `data/change.tsv`, `PHIONE_DATA` |
| `fault.rs` | Why a letter was not taken, never with the password | - |
| `main.rs` | `phione --serve`, `phione --check`, `phione --mail <address>` | `Set` |

## Where it is going

```mermaid
flowchart TB
  subgraph today["built"]
    mail["mail"]
  end
  subgraph next["planned (PLAN.md)"]
    account["account"]
    sign["sign: the one sign-in, the way back to each app"]
    session["session and device"]
    code["code: sign in by a code mailed"]
    access["access: invitations, approvals"]
    wallet["wallet: crypto accounts"]
    theme["theme and experience"]
    plan["plan, family, storage, bill"]
    stream["stream"]
    together["working together"]
    crash["crash: what broke in an app, kept"]
  end
  sign --> account
  code --> mail
  access --> mail
  session --> account
  wallet --> account
  theme --> account
  plan --> account
  stream --> session
  together --> session
```
