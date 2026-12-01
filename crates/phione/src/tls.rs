//! TLS over a socket to the mail server, trusting the roots the system's
//! own store holds and Mozilla's (TODO.md: one TLS for Phione and Phiogy's
//! `net/tls.rs`, which this follows).

use std::io::Error;
use std::net::TcpStream;
use std::sync::{Arc, OnceLock};

/// The TLS a wire is read and written through.
pub type Secure = Box<rustls::StreamOwned<rustls::ClientConnection, TcpStream>>;

/// What the system trusts, once.
fn config() -> Option<Arc<rustls::ClientConfig>> {
    static MADE: OnceLock<Option<Arc<rustls::ClientConfig>>> = OnceLock::new();
    MADE.get_or_init(|| {
        let mut root = rustls::RootCertStore::empty();
        rustls_native_certs::load_native_certs().certs.into_iter().for_each(|cert| _ = root.add(cert));
        root.extend(webpki_roots::TLS_SERVER_ROOTS.iter().cloned());
        let provider = Arc::new(rustls::crypto::ring::default_provider());
        let config = rustls::ClientConfig::builder_with_provider(provider).with_safe_default_protocol_versions().ok()?;
        Some(Arc::new(config.with_root_certificates(root).with_no_client_auth()))
    })
    .clone()
}

/// TLS to a host of that name over a socket.
pub fn over(host: &str, socket: TcpStream) -> std::io::Result<Secure> {
    let name = rustls::pki_types::ServerName::try_from(host.to_string()).map_err(Error::other)?;
    let config = config().ok_or_else(|| Error::other(host.to_string()))?;
    let connection = rustls::ClientConnection::new(config, name).map_err(Error::other)?;
    Ok(Box::new(rustls::StreamOwned::new(connection, socket)))
}
