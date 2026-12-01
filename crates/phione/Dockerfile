# Phione alone, for a Linux server: `phione`, no window. Built from
# phikit's root, as Phiogy's line is (its script/ship.sh shows how the
# context is cut down to the crates a program builds):
#
#   docker build -f crates/phione/Dockerfile -t phione .
#
# Phiora stands in front of it (puikit: app/docker-compose.yml, the
# service `phione`, sharing Phiora's network), so nothing here is opened
# to the outside. It reads its tables through `phitable`, not appkit, so
# no window libraries are needed to build it or run it.
FROM rust:1.95-bookworm AS build
WORKDIR /src
COPY . .
ENV CARGO_PROFILE_RELEASE_LTO=false CARGO_PROFILE_RELEASE_CODEGEN_UNITS=16 \
    CARGO_PROFILE_RELEASE_DEBUG=false
RUN cargo build --release -p phione --bin phione && cp target/release/phione /phione

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* && useradd --system --no-create-home phione \
    && mkdir -p /data/phione && chown phione /data/phione && chmod 700 /data/phione
COPY --from=build /phione /usr/local/bin/phione
USER phione
# The server's own rows, and a mail server changed while it runs, are
# kept here (PHI_ONE_DATA); compose gives it a volume so they outlive the
# container.
ENV PHI_ONE_DATA=/data/phione
VOLUME /data/phione
# Where it listens and the mail server are data/serve.tsv and
# data/mail.tsv. From the system: PHI_MAIL_KEY (the word Phiora sends),
# PHI_MAIL_ADMIN_KEY (the word that sees and changes the mail server),
# PHI_MAIL_USER and PHI_MAIL_PASS (the mailbox).
CMD ["phione", "--serve"]
