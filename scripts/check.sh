#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
cargo fmt --all -- --check
cargo clippy --workspace --exclude couple-voice --all-targets -- -D warnings
cargo test --workspace --exclude couple-voice
./scripts/check-windows.sh
if command -v cargo-deny >/dev/null; then cargo deny check licenses bans; else echo "cargo-deny not installed: skipped"; fi
if [ -f app/package.json ]; then
  # Cloud agent sessions have a pre-installed Chromium; CI installs its own (see playwright.config.ts).
  if [ -z "${CI:-}" ] && [ -z "${PW_CHROMIUM_PATH:-}" ] && [ -x /opt/pw-browsers/chromium ]; then
    export PW_CHROMIUM_PATH=/opt/pw-browsers/chromium
  fi
  (cd app && pnpm install --frozen-lockfile && pnpm lint && pnpm typecheck && pnpm test && pnpm build && pnpm test:e2e)
  # The Tauri shell embeds app/dist, so it is type-checked for Windows after the build (D42).
  if [ -d app/src-tauri ]; then
    cargo clippy -p couple-voice --target x86_64-pc-windows-msvc -- -D warnings
  fi
fi
echo "ALL CHECKS PASSED"
