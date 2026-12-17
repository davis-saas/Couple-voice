# Status

The single place that says where the project stands. Update it in the same commit as the work.

Status values: `todo`, `in progress`, `done`, `built, not validated (H…)`, `waiting for user`,
`blocked: <reason>`.

## Now

- **Next task**: M1-T1.
- **Waiting for the user**: nothing.
- **Last updated**: 2026-12-17, milestone M0 done.

## Hardware checks and gates

| ID | What | Status | Result file |
|---|---|---|---|
| H0a | Capture works on both PCs | todo | |
| H0b | Room measured with `cv-probe` | todo | |
| G1 | Decide how to continue after H0b | todo | |
| H1 | Mic chain in a real call, no window | todo | |
| G2 | Decide how to continue after H1 | todo | |
| H2 | The app on both PCs | todo | |
| H3 | Call check and 30-minute session | todo | |
| G3 | Signing choice | todo | |

## Tasks

| Task | Title | Status | Notes |
|---|---|---|---|
| M0-T1 | Workspace, tooling, check script | done | cargo-deny 0.22.3 installed locally; `[graph] targets` form taken from its template |
| M0-T2 | Front-end skeleton | done | Template ships oxlint, not ESLint or Prettier (D41) |
| M0-T3 | Tauri shell skeleton | done | Type-checked and linted for Windows from Linux (D42); the real build comes with CI in M0-T4 |
| M0-T4 | Continuous integration | done | Run 50025765597: both jobs green; artifacts cv-probe, installer, ui-screenshots |
| M1-T1 | Constants, levels, statistics | todo |  |
| M1-T2 | High-pass filter | todo |  |
| M1-T3 | Noise suppression wrapper | todo |  |
| M1-T4 | Level report encoding | todo |  |
| M1-T5 | Front end of the engine | todo |  |
| M1-T6 | Trace files | todo |  |
| M1-T7 | Basic signal generators | todo |  |
| M1-T8 | Solo statistics and gain advice | todo |  |
| M2-T1 | Backend traits and frame assembler | todo |  |
| M2-T2 | File and simulated backends | todo |  |
| M2-T3 | Windows backend: devices and capture | todo |  |
| M2-T4 | Windows input volume | todo |  |
| M2-T5 | `cv-probe devices`, `solo`, `record` | todo |  |
| M2-T6 | Hand over H0a | todo | STOP |
| M3-T1 | Partner envelope | todo |  |
| M3-T2 | Listener statistics and lag | todo |  |
| M3-T3 | Derived values, verdict, profile | todo |  |
| M3-T4 | Remaining advice rules and text | todo |  |
| M3-T5 | Simulation model | todo |  |
| M3-T6 | Two-PC world and simulated calibration | todo |  |
| M4-T1 | Identity and trust store | todo |  |
| M4-T2 | Control message types | todo |  |
| M4-T3 | Node and link | todo |  |
| M4-T4 | Pairing | todo |  |
| M4-T5 | Discovery | todo |  |
| M4-T6 | Peer manager | todo |  |
| M5-T1 | Config, data folder, profile store, parameters | todo |  |
| M5-T2 | Monitor runner | todo |  |
| M5-T3 | Calibration orchestrator | todo |  |
| M5-T4 | Controller, part 1: devices, link, calibration | todo |  |
| M5-T5 | `cv-probe pair`, `calibrate`, `status`, `trace` | todo |  |
| M5-T6 | Hand over H0b | todo | STOP |
| M5-T7 | Take in the H0b results | todo |  |
| M6-T1 | Gate logic | todo |  |
| M6-T2 | Gain stage and limiter | todo |  |
| M6-T3 | Engine | todo |  |
| M6-T4 | Output queue | todo |  |
| M6-T5 | Trace replay | todo |  |
| M6-T6 | Simulation acceptance | todo |  |
| M6-T7 | Tuning on real traces | todo |  |
| M7-T1 | Render and loopback | todo |  |
| M7-T2 | Full runner | todo |  |
| M7-T3 | Controller, part 2: mic chain | todo |  |
| M7-T4 | Latency test | todo |  |
| M7-T5 | `cv-probe run` and `latency` | todo |  |
| M7-T6 | Hand over H1 | todo | STOP |
| M7-T7 | Take in the H1 results | todo |  |
| M8-T1 | Controller, part 3: advice actions, settings, persistence | todo |  |
| M8-T2 | TypeScript bindings | todo |  |
| M8-T3 | Tauri shell | todo |  |
| M8-T4 | Front-end foundation | todo |  |
| M8-T5 | Screens: Setup, Home, Pair | todo |  |
| M8-T6 | Screens: Calibrate, Results | todo |  |
| M8-T7 | Screens: Mic chain, Settings | todo |  |
| M8-T8 | Diagnostics and traces from the app | todo |  |
| M8-T9 | Interface review pass | todo |  |
| M8-T10 | Hand over H2 | todo | STOP |
| M8-T11 | Take in the H2 results | todo |  |
| M9-T1 | Call check analysis | todo |  |
| M9-T2 | Call check flow | todo |  |
| M9-T3 | Tray, autostart, window lifetime | todo |  |
| M9-T4 | Hand over H3 | todo | STOP |
| M9-T5 | Take in the H3 results | todo |  |
| M10-T1 | User documentation | todo |  |
| M10-T2 | Licences | todo |  |
| M10-T3 | Release workflow | todo |  |
| M10-T4 | Signing decision | todo | Gate G3 |
| M10-T5 | Release | todo |  |

## Follow-ups

Problems found that are not part of the current task. Add a line; do not fix them on the side.

| Found in | Problem | Status |
|---|---|---|
| | | |

## Log

One line per finished task or event, newest first.

| Date | Task | What happened |
|---|---|---|
| 2026-12-17 | M0-T4 | CI with linux and windows jobs. First run failed on Linux (no `llvm-rc` on the path); fixed. Run 50025765597 green on both jobs with all three artifacts. The installer is built but not run |
| 2026-12-17 | M0-T3 | Tauri crate `couple-voice` with `cv_get_state`, config per spec, icon set from a drawn 1024 px icon. `cargo clippy -p couple-voice --target x86_64-pc-windows-msvc` passes here; not built or run yet |
| 2026-12-17 | M0-T2 | Vite react-ts app with Zustand, Tauri API, Vitest, Playwright; mock with fixture `first-run`. Lint, typecheck, unit, build and e2e pass; screenshot looked at |
| 2026-12-17 | M0-T1 | Workspace with six crates, toolchain 1.97.0, check scripts, deny.toml. `check.sh` passes; `cv-probe --version` prints `cv-probe 0.1.0` |
| 2026-12-17 | Plan | Two independent cold reads of the plan gave 48 findings; all worked in. The design model had a mistake (loud step not louder); corrected, re-run, verdict limits derived again (D30) |
| 2026-12-10 | Plan | Detailed plan written. Library APIs verified by three probes; gate design checked in simulation |
