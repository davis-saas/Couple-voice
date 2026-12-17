#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
cargo fmt --all -- --check
cargo clippy --workspace --exclude couple-voice --all-targets -- -D warnings
cargo test --workspace --exclude couple-voice
./scripts/check-windows.sh
if command -v cargo-deny >/dev/null; then cargo deny check licenses bans; else echo "cargo-deny not installed: skipped"; fi
if [ -f app/package.json ]; then
  (cd app && pnpm install --frozen-lockfile && pnpm lint && pnpm typecheck && pnpm test && pnpm build && pnpm test:e2e)
fi
echo "ALL CHECKS PASSED"
