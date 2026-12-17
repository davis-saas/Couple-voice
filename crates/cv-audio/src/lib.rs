//! cv-audio. See `docs/plan/02-architecture.md` section 3.
#![deny(unsafe_code)] // allowed only in the windows module, added in M2-T3
#![cfg_attr(test, allow(clippy::unwrap_used, clippy::expect_used, clippy::panic))]

#[cfg(test)]
mod tests {
    #[test]
    fn placeholder() {
        assert_eq!(env!("CARGO_PKG_VERSION"), "0.1.0");
    }
}
