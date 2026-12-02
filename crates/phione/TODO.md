# Phione - to do

## mail (built)

- [x] Letters from Phiora's mail webhook, with the shared word (`serve.rs`)
- [x] SMTP to GoDaddy over TLS (465) or STARTTLS (587), signing in by PLAIN or LOGIN (`smtp.rs`)
- [x] Letters that cannot add a header or a second address; words in base64 (`letter.rs`)
- [x] Every setting a table, a server's own rows before them (`set.rs`, `PHI_ONE_DATA`)
- [x] `phione --mail <address>` to try the mail server; `phione --check` to try it with no letter
- [x] The mail server changed while it runs, within `data/change.tsv`, tried before kept (`change.rs`)
- [x] TLS with GoDaddy checked from this machine (hello and goodbye; sign-in needs the password, on the server)
- [ ] On the server: the image, `PHI_MAIL_KEY`, `PHI_MAIL_ADMIN_KEY`, `PHI_MAIL_PASS` in `.env`, `docker compose up -d phione`
      (the user, or GitHub Actions once deploys run there)
- [ ] A letter that fails is kept and tried again, not lost
- [ ] Letters in HTML beside the text, from the same templates

## shared parts

- [ ] One TLS for Phione and Phiogy (`phiogy/src/net/tls.rs`): one module both use
- [x] `PTable` in a crate of its own (`phitable`), so a service reads its tables without gpui; appkit hands it on

## the rest of Phi One (PLAN.md)

- [ ] sign: the one sign-in and the way back to each app (Phiora's `sign.mjs` pass and take, moved here)
- [x] code: sign in by a code mailed, no password needed; the first code makes the account (`code.rs`, Phiora `code.mjs`)
- [ ] code: the welcome page that changes the name and handle a code made; Phione's own sign-in page
- [x] crash: the apps keep their last steps and send what broke the next time they open; Phiora adds who; Phione keeps it by day (`crash.rs`)
- [ ] crash: the notice the app shows (screen 15) and the crashes page on Access (16)
- [ ] crash: what breaks outside Rust (the GPU driver, the system ending the app): a minidump, or a mark left on opening and gone on closing
- [ ] account, session, device, access, wallet, theme, experience, plan, family, storage, bill, stream, together
- [ ] Send every letter in two parts, the words and the box of light: fill `data/letter/letter.html` in the letter's theme (`theme.tsv`, shaded by `shade.tsv`) from `brand.tsv`, `part.tsv` and `word.tsv`, as `doc/letter/draw.py` does, the words part made from the same `word.tsv` so the words live once; the mark and the face on the CDN (`phiegg.com/cdn/mail/`); Phiora's letters through the same frame, with the person's theme; the two planned letters (password changed, an invitation to join) sent where they happen.
