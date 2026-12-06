# Phione - specs

One row a requirement. "Source" is the standard or the house file it answers to; "Today" is where it stands.

| Part | Must | Source | Reference | Today |
| --- | --- | --- | --- | --- |
| serve | Answer only a caller that sends the shared word; with no word set, answer nobody | house rule: services stand behind Phiora | `phiogy/src/exchange` (the line's `trust`) | built, `tests/mail.rs` `with_no_word_set_nobody_is_answered` |
| serve | Take exactly what Phiora's mail webhook sends: `POST {from,to,subject,text}` with `Authorization: Bearer` | puikit `app/phiora-server/src/mail.mjs` 20-26 | same | built, `the_door_takes_phioras_letters_only_with_the_word` |
| serve | Never send as another address than the mailbox's own | GoDaddy refuses a foreign From; SPF of phiogy.com | `data/mail.tsv` | built |
| letter | One address to send to; nothing in it or the subject can end a line or add a header | RFC 5322 3.6, 2.2 | - | built, `a_letter_cannot_add_a_header_or_a_second_address` |
| letter | Words of any language arrive whole | RFC 2045 6.8 (base64), RFC 2047 (encoded words) | - | built, `a_subject_outside_ascii_is_an_encoded_word` |
| smtp | TLS from the first byte on 465, STARTTLS on 587 | RFC 8314 3.3, RFC 3207 | GoDaddy: smtpout.secureserver.net 465 | built (TLS and hello with GoDaddy tried by `phione --check`; sign-in on the server) |
| smtp | Sign in by PLAIN, else LOGIN | RFC 4954, RFC 4616 | - | built, two tests |
| smtp | A password never travels plain to another machine; a fault never holds it | house rule | - | built, two tests |
| set | Every setting a table in `data/`; a server's own rows go first; secrets only from the system | memory: no data in code | `phicore/table` (`phitable`) | built |
| change | The mail provider changes while Phione runs, only with the administrators' word, only within the table's limits, tried before kept, the one before kept | the user, 2026-12-01: GoDaddy will not always be the provider | `data/change.tsv` | built, `tests/change.rs` (five tests) |
| tls | GoDaddy's chain (Starfield Root G2) is trusted on every machine | rustls, Mozilla's roots | `webpki-roots` | built, `phione --check` from Windows |
| sign | One sign-in for every app and every domain, with the way back to the app it came from | puikit `app/phiora-server/src/sign.mjs` | old JS Phione (PLAN.md) | planned |
| code | Sign in by a code mailed, no password; the first code makes the account, and joining names it (Phiora `POST /auth/profile`); a handle never tells whether it has an address; a phone number is refused until Phione can text a code | the user, 2026-12-01: hello.phiogy refused, no paste on the phone | Phiora `src/code.mjs` | built, `tests/code.rs` (six), Phiora `test/code.test.mjs` (four), Phiogy `test/code.rs` (two) |
| crash | An app's crash reaches the server with the steps before it, never what was typed; who sent it is the server's to say | the user, 2026-12-01: follow what the person did, log wherever they crash | appkit `src/service/crash.rs` (`PCrash`), Phiora `src/crash.mjs` | built, `tests/crash.rs` (four), appkit `test/service/crash.rs`, Phiora `test/crash.test.mjs` |
