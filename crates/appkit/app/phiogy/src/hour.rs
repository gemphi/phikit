//! The hour on the person's own clock, for what they write, and the
//! moment, which makes the id of a message of theirs. In a browser
//! there is no clock to ask here yet: the hour is left out, and the
//! moment is a count.

/// The hour now, written as `format` says (`%H:%M`).
#[cfg(not(target_family = "wasm"))]
pub fn now(format: &str) -> String {
    chrono::Local::now().format(format).to_string()
}

#[cfg(target_family = "wasm")]
pub fn now(_: &str) -> String {
    String::new()
}

/// A moment (thousandths of a second since 1970) on the person's own
/// clock, written as `format` says; and whether it is today.
#[cfg(not(target_family = "wasm"))]
pub fn of(moment: u128, format: &str) -> String {
    use chrono::TimeZone;
    chrono::Local.timestamp_millis_opt(i64::try_from(moment).unwrap_or_default()).single().map(|time| time.format(format).to_string()).unwrap_or_default()
}
#[cfg(target_family = "wasm")]
pub fn of(_: u128, _: &str) -> String {
    String::new()
}

/// A moment no other thing of this window was given: now, or the one
/// after the last given. Several things said in the same thousandth of a
/// second (files chosen together) are still told apart by it, and stand
/// in the order they were said.
pub fn fresh() -> u128 {
    use std::sync::atomic::{AtomicU64, Ordering};
    static LAST: AtomicU64 = AtomicU64::new(0);
    let now = moment() as u64;
    let before = LAST.fetch_update(Ordering::SeqCst, Ordering::SeqCst, |last| Some(now.max(last + 1))).unwrap_or(now);
    now.max(before + 1) as u128
}

/// The moment now: thousandths of a second since 1970.
#[cfg(not(target_family = "wasm"))]
pub fn moment() -> u128 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |since| since.as_millis())
}

#[cfg(target_family = "wasm")]
pub fn moment() -> u128 {
    use std::sync::atomic::{AtomicU64, Ordering};
    static COUNT: AtomicU64 = AtomicU64::new(0);
    COUNT.fetch_add(1, Ordering::Relaxed) as u128
}
