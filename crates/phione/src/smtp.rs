//! One letter handed to a mail server, as SMTP says (RFC 5321): hello,
//! the wire made private, signing in as the mailbox, who from and to, the
//! letter, goodbye. A password goes only over a private wire, or plain to
//! this machine alone (tests).

use std::io::{Read, Write};
use std::net::{TcpStream, ToSocketAddrs};

use base64::Engine;
use base64::engine::general_purpose::STANDARD;

use crate::fault::Fault;
use crate::letter::Letter;
use crate::set::{Mail, Security};
use crate::tls;

/// Hand `letter` to the server `mail` names, known by `id`.
pub fn send(mail: &Mail, letter: &Letter, id: &str) -> Result<(), Fault> {
    let mut talk = open(mail)?;
    talk.ask(&format!("MAIL FROM:<{}>", letter.sender()), &[250])?;
    talk.ask(&format!("RCPT TO:<{}>", letter.to()), &[250, 251])?;
    talk.ask("DATA", &[354])?;
    talk.ask(&format!("{}.", letter.write(chrono::Utc::now(), id)), &[250])?;
    // The letter is taken; a goodbye the server does not answer changes nothing.
    _ = talk.say("QUIT");
    Ok(())
}

/// Whether the server `mail` names takes Phione: hello, the wire made
/// private, signed in, goodbye, and no letter.
pub fn check(mail: &Mail) -> Result<(), Fault> {
    let mut talk = open(mail)?;
    _ = talk.say("QUIT");
    Ok(())
}

/// A talk with the server, said hello to, private and signed in.
fn open(mail: &Mail) -> Result<Talk, Fault> {
    let near = matches!(mail.host.as_str(), "localhost" | "127.0.0.1" | "::1");
    if mail.security == Security::None && !near {
        return Err(Fault::Open);
    }
    let at = (mail.host.as_str(), mail.port).to_socket_addrs()?.next().ok_or(Fault::Open)?;
    let socket = TcpStream::connect_timeout(&at, mail.wait)?;
    socket.set_read_timeout(Some(mail.wait))?;
    socket.set_write_timeout(Some(mail.wait))?;
    let wire = match mail.security {
        Security::Tls => Wire::Secure(tls::over(&mail.host, socket)?),
        Security::StartTls | Security::None => Wire::Plain(socket),
    };
    let mut talk = Talk { wire, held: Vec::new() };
    talk.expect(&[220])?;
    let hello = format!("EHLO {}", mail.hello);
    let mut offer = talk.ask(&hello, &[250])?;
    if mail.security == Security::StartTls {
        match offer.offers("STARTTLS") {
            true => talk.ask("STARTTLS", &[220])?,
            false => return Err(Fault::Open),
        };
        talk = talk.secure(&mail.host)?;
        offer = talk.ask(&hello, &[250])?;
    }
    if !mail.user.is_empty() {
        sign(&mut talk, &offer, &mail.user, &mail.pass)?;
    }
    Ok(talk)
}

/// Sign in as the mailbox the way the server offers: PLAIN, or LOGIN.
fn sign(talk: &mut Talk, offer: &Said, user: &str, pass: &str) -> Result<(), Fault> {
    match (offer.offers_auth("PLAIN"), offer.offers_auth("LOGIN")) {
        (true, _) => talk.ask(&format!("AUTH PLAIN {}", STANDARD.encode(format!("\0{user}\0{pass}"))), &[235]).map(drop),
        (false, true) => {
            talk.ask("AUTH LOGIN", &[334])?;
            talk.ask(&STANDARD.encode(user), &[334])?;
            talk.ask(&STANDARD.encode(pass), &[235]).map(drop)
        }
        (false, false) => Err(Fault::Sign),
    }
}

/// The wire, plain or private.
enum Wire {
    Plain(TcpStream),
    Secure(tls::Secure),
}

impl Read for Wire {
    fn read(&mut self, into: &mut [u8]) -> std::io::Result<usize> {
        match self {
            Wire::Plain(socket) => socket.read(into),
            Wire::Secure(secure) => secure.read(into),
        }
    }
}

impl Write for Wire {
    fn write(&mut self, from: &[u8]) -> std::io::Result<usize> {
        match self {
            Wire::Plain(socket) => socket.write(from),
            Wire::Secure(secure) => secure.write(from),
        }
    }

    fn flush(&mut self) -> std::io::Result<()> {
        match self {
            Wire::Plain(socket) => socket.flush(),
            Wire::Secure(secure) => secure.flush(),
        }
    }
}

/// One answer of the server: its code and each line's words.
struct Said {
    code: u16,
    line: Vec<String>,
}

impl Said {
    /// Whether the hello's answer offers `what` (`STARTTLS`).
    fn offers(&self, what: &str) -> bool {
        self.line.iter().any(|line| line.split_whitespace().next().is_some_and(|word| word.eq_ignore_ascii_case(what)))
    }

    /// Whether it offers signing in by `way` (`AUTH PLAIN LOGIN`).
    fn offers_auth(&self, way: &str) -> bool {
        self.line.iter().any(|line| {
            let mut word = line.split([' ', '=']);
            word.next().is_some_and(|first| first.eq_ignore_ascii_case("AUTH")) && word.any(|offered| offered.eq_ignore_ascii_case(way))
        })
    }
}

/// The talk with the server: the wire, and what has come but not been read.
struct Talk {
    wire: Wire,
    held: Vec<u8>,
}

impl Talk {
    /// Say a line.
    fn say(&mut self, words: &str) -> std::io::Result<()> {
        self.wire.write_all(words.as_bytes())?;
        self.wire.write_all(b"\r\n")?;
        self.wire.flush()
    }

    /// Say a line and read the answer, which must have one of `want`.
    fn ask(&mut self, words: &str, want: &[u16]) -> Result<Said, Fault> {
        self.say(words)?;
        self.expect(want)
    }

    /// Read the answer, which must have one of `want`.
    fn expect(&mut self, want: &[u16]) -> Result<Said, Fault> {
        let said = self.answer()?;
        match want.contains(&said.code) {
            true => Ok(said),
            false => Err(Fault::Refused { code: said.code, said: said.line.join(" ") }),
        }
    }

    /// The server's next whole answer: lines `250-...` until one `250 ...`.
    fn answer(&mut self) -> std::io::Result<Said> {
        let mut line = Vec::new();
        loop {
            let read = self.line()?;
            let code = read.get(..3).and_then(|code| code.parse().ok()).ok_or_else(|| std::io::Error::other(read.clone()))?;
            line.push(read.get(4..).unwrap_or_default().to_string());
            if read.as_bytes().get(3) != Some(&b'-') {
                return Ok(Said { code, line });
            }
        }
    }

    /// The next line the server sent.
    fn line(&mut self) -> std::io::Result<String> {
        loop {
            if let Some(end) = self.held.windows(2).position(|pair| pair == b"\r\n") {
                let line = String::from_utf8_lossy(&self.held[..end]).into_owned();
                self.held.drain(..end + 2);
                return Ok(line);
            }
            let mut chunk = [0u8; 2048];
            match self.wire.read(&mut chunk)? {
                0 => return Err(std::io::ErrorKind::UnexpectedEof.into()),
                read => self.held.extend_from_slice(&chunk[..read]),
            }
        }
    }

    /// The same talk over TLS, after the server said it is ready for it.
    fn secure(self, host: &str) -> Result<Talk, Fault> {
        match self.wire {
            Wire::Plain(socket) => Ok(Talk { wire: Wire::Secure(tls::over(host, socket)?), held: Vec::new() }),
            Wire::Secure(_) => Err(Fault::Open),
        }
    }
}
