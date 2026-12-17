//! `cv-probe`: the command-line tool. See `docs/plan/06-milestones.md`, M2-T5 and later.
#![forbid(unsafe_code)]
#![cfg_attr(test, allow(clippy::unwrap_used, clippy::expect_used, clippy::panic))]

use clap::Parser;

/// Measures microphones for Couple Voice.
#[derive(Debug, Parser)]
#[command(name = "cv-probe", version)]
struct Cli {}

fn main() {
    let _cli = Cli::parse();
}

#[cfg(test)]
mod tests {
    use super::Cli;
    use clap::CommandFactory;

    #[test]
    fn cli_is_valid() {
        Cli::command().debug_assert();
    }
}
