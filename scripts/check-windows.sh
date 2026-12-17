#!/usr/bin/env bash
# Type-check the Windows-only audio code from Linux. See docs/plan/02-architecture.md section 12.
set -euo pipefail
cd "$(dirname "$0")/.."
cargo check -p cv-audio --target x86_64-pc-windows-msvc
cargo clippy -p cv-audio --target x86_64-pc-windows-msvc -- -D warnings
