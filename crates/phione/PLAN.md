# Phione - plan

Phione (Phi One) is the one account across every app, as Google One and an Apple Account are: one sign-in for every
app and domain, and everything that belongs to the person rather than to one app (sessions, devices, wallets, plan,
family, storage, bills, themes, experiences, streams, working together). Today it is a service on the server, set up
entirely by tables; the same crate later carries the account's own pages on the desktop and the phone, on appkit.

Everything below "built" is suggested, not decided.

## What the old JavaScript Phione had

Read on 2026-12-01 from the D drive (`phiadk/old-phiadk-js/app/phione`, `phiadk/app-backups/phione`,
`agents/phinet/.../phione` in Java, `agents/phiace/agents/phione`, and the mock Google One page
`phiadk/phiadk-js/web/app/phione/page.tsx`). Most of it was UI or a schema; the Java backend was the only real logic.

| Area | The old one | Real or only shown | Becomes |
| --- | --- | --- | --- |
| Identity and profiles | One identity, many personas (personal, work, dev); roles user, admin, agent | real (Java) | `account` |
| Sign-in, sign-out, token check | Email and password, a `phi_` token, other services resolve the token | real, tokens in memory only | `sign`, `session` |
| Sessions and devices | Device, place, address, current; revoke; trusted devices | shown | `session` |
| Linked accounts | Google, Microsoft, GitHub, Apple; a real Google link through PhiMan | partly | `link` |
| Security | Password, two steps, API tokens, audit log, recovery email | shown | `guard` |
| Wallet | Every profile has a ledger account with a seed balance; accounts of kind checking, savings, credit, investment, wallet; crypto only as a way to pay | real ledger, crypto shown | `wallet` |
| Plan | Giga, Tera, Peta; add-ons; usage meters | shown | `plan` |
| Subscriptions, bills, receipts, invoices, payment ways | Full tables, monthly totals, overdue | schema | `bill` |
| Storage | A vault: kind, size, folder, tags, encrypted, shared with; a quota | schema | `storage` |
| Family | Owner, admin, member, child; spending limits and parental controls planned | schema | `family` |
| Themes and appearance | 16 themes, dark and light, icon variant, 10 patterns, accents | shown, never kept | `theme` |
| Experience | Onboarding journey (plan, billing, workspace); preferences planned | config | `experience` |
| Activity and streams | Agent activity feed with likes, reshares, comments; telemetry stream | shown | `stream` |
| Working together | Storage `shared_with`, family sharing | schema | `together` |
| Connected agents | Tier, status, last used | shown | `agent` |
| Orders, wishlist, drops, reels | Kept in the browser only | shown | left to the shop apps |
| Mail and codes | none | - | `mail` (built), `code` |
| Ways back to each app | none (Phiora's `sign.mjs` has them today) | - | `sign` |

## Folders, today and suggested

| Folder or file | Holds | Status |
| --- | --- | --- |
| `data/serve.tsv`, `route.tsv`, `word.tsv` | Where it listens, its routes, its words | built |
| `data/mail.tsv` | The mail server, security, the mailbox | built |
| `src/set.rs` | The tables, a server's own rows, the secrets | built |
| `src/serve.rs` | The door: the word, the routes | built |
| `src/letter.rs`, `smtp.rs`, `tls.rs`, `fault.rs` | Letters out through the house mailbox | built |
| `src/account.rs` + `data/account.tsv` | The person: handle, name, email, roles, profiles | suggested |
| `src/sign.rs` + `data/app.tsv` | The one sign-in; every app and domain and its way back | suggested |
| `src/code.rs` + `data/code.tsv` | Codes mailed to sign in and sign up (Phiora's `code.mjs` decides who they sign in) | built |
| `src/session.rs` | Sessions and devices, revoking them | suggested |
| `src/access.rs` | Invitations and approvals (Phiora's `access.mjs` today) | suggested |
| `src/crash.rs` + `data/crash.tsv` | What broke in an app, with the steps before it, kept by day (the app's side is appkit's `PCrash`) | built |
| `src/wallet.rs`, `plan.rs`, `bill.rs`, `storage.rs`, `family.rs` | The person's money, plan, bills, storage, family | suggested |
| `src/theme.rs`, `experience.rs` | Looks and journeys that follow the person to every app | suggested |
| `src/stream.rs`, `together.rs` | Live streams, shared work | suggested |
| `src/page/` | The account's pages on appkit, for the desktop and the phone | suggested |

## Order of work

```mermaid
flowchart LR
  mail["1 mail<br/>built"] --> code["2 code<br/>sign up and sign in by a code"]
  mail --> crash["3 crash<br/>apps report what broke"]
  code --> sign["4 sign<br/>the one sign-in, the way back to each app"]
  sign --> account["5 account + session<br/>moved from Phiora"]
  account --> access["6 access<br/>invitations, approvals"]
  account --> money["7 wallet, plan, bill"]
  account --> look["8 theme, experience"]
  account --> live["9 stream, together"]
  account --> page["10 pages on appkit<br/>desktop and phone"]
```

## How one sign-in goes (step 4)

```mermaid
sequenceDiagram
  participant App as An app (phisum.com, the phone)
  participant One as Phione (one.<domain>)
  participant Mail as Mail
  App->>One: /sign?app=phisum&back=/where-they-were
  One->>One: is "back" one of phisum's own (data/app.tsv)?
  One->>Mail: a code to the person's email
  Mail-->>One: the person types the code
  One-->>App: back with a pass (once, two minutes)
  App->>One: trade the pass
  One-->>App: the person, signed in on the app's own domain
```
