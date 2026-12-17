# 06. Milestones and tasks

How to read a task:

- **Needs**: tasks that must be done first.
- **Spec**: where the behaviour is defined. Read it before coding. Do not restate it in code
  comments; link to it.
- **Files**: what to create or change. Paths are from the repository root.
- **Do**: the steps.
- **Done when**: checks that must all pass. "Check passes" means `./scripts/check.sh` exits 0.
  From M0-T4 on, every task also needs the CI run for its last commit to be green on both jobs.
  Before M0-T4 there is no CI.

One task is sized for one agent session. Finish it completely, update `STATUS.md`, commit, push.

Every task names files. They are the expected result, not a limit: add a helper file when the code
needs one, and keep module names as given so later tasks find them.

Tasks marked **STOP** end with something only the user can do. Hand over the instructions, record
the state in `STATUS.md`, and continue only with tasks listed under "Meanwhile".

## Order and parallel work

```
M0 ─► M1 ─┬─► M2 ─► H0a
          ├─► M3 ─┬──────────────► M6 ─┐
          └─► M4 ─┴─► M5 ─► H0b ─► G1  ├─► M7 ─► H1 ─► G2 ─► M8 ─► H2 ─► M9 ─► H3 ─► M10 ─► G3
                                       │
                      (M2 also feeds M5 and M7)
```

Safe to run in parallel, because they touch different crates:

- M2, M3 and M4 after M1. M4-T2 is the one M4 task inside `cv-core` and needs the types of
  M3-T3: the agent that does M3 does it right after M3-T3. M4-T1 and M4-T5 can start at once;
  M4-T3, M4-T4 and M4-T6 wait for M4-T2.
- M6-T1 to M6-T6 alongside M4 and M5. M6-T5 adds a file to `cv-probe`: do not run it while M5-T5
  is in progress.
- The front-end tasks M8-T4 to M8-T7 alongside M9-T1.

Two agents must never work in the same crate at the same time. One agent working alone simply
follows the order of this file and of `STATUS.md`.

---

## M0. Scaffold

Goal: an empty but complete project. Every later task only adds code.

### M0-T1 Workspace, tooling, check script

- **Needs**: nothing.
- **Spec**: `02-architecture.md` sections 2 to 5.
- **Files**: `Cargo.toml`, `rust-toolchain.toml`, `rustfmt.toml`, `.gitignore`, `LICENSE`,
  `CHANGELOG.md`, `deny.toml`, `scripts/check.sh`, `scripts/check-windows.sh`,
  `crates/{cv-core,cv-sim,cv-net,cv-audio,cv-app}/{Cargo.toml,src/lib.rs}`,
  `crates/cv-probe/{Cargo.toml,src/main.rs}`.
- **Do**:
  1. Create the workspace exactly as in the architecture document. Add `app/src-tauri` to
     `members` only in M0-T3.
  2. Each library crate: `#![forbid(unsafe_code)]` (not `cv-audio`, which uses
     `#![deny(unsafe_code)]` and allows it in its `windows` module later), `[lints] workspace = true`,
     one placeholder test.
  3. `cv-probe`: `clap` with `--version` only.
  4. `LICENSE`: MIT, copyright "Couple Voice contributors".
  5. `deny.toml`: allow MIT, Apache-2.0, BSD-1-Clause, BSD-2-Clause, BSD-3-Clause, ISC, Zlib,
     Unicode-3.0, MPL-2.0, CC0-1.0, OpenSSL; deny everything else. (BSD-1-Clause is the licence of
     the test crate `assert_no_alloc`.) Add exceptions only with a decisions entry.
     Limit the check to the target that ships (`x86_64-pc-windows-msvc`) with the `targets`
     setting; take its exact form from the cargo-deny documentation for the installed version.
  6. `rustfmt.toml`: `max_width = 110`.
  7. `scripts/check.sh`:

     ```bash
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
     ```

  8. `scripts/check-windows.sh`: the two commands from architecture section 12. Until `cv-audio`
     has Windows code they still must pass.
- **Done when**: check passes; `cargo run -p cv-probe -- --version` prints `cv-probe 0.1.0`.

### M0-T2 Front-end skeleton

- **Needs**: M0-T1.
- **Spec**: `05-app-and-ui-spec.md` section 4; architecture section 4 (front-end versions).
- **Files**: `app/` (everything except `src-tauri`).
- **Do**:
  1. `pnpm create vite@latest app --template react-ts`, non-interactive. Keep the versions it
     installs.
  2. Add `zustand`, `@tauri-apps/api`; dev: `@tauri-apps/cli`, `vitest`, `@testing-library/react`,
     `jsdom`, `@playwright/test`, `eslint` and `prettier` as set up by the template.
  3. Scripts in `package.json`: `dev`, `build`, `lint`, `typecheck` (`tsc --noEmit`), `test`
     (`vitest run`), `test:e2e` (`playwright test`), `tauri`.
  4. `src/ipc/client.ts` and `src/ipc/mock.ts` with a hand-written minimal state
     `{ app_version }`. One fixture, `first-run`. One screen that shows "Couple Voice" and the
     version.
  5. Playwright: `webServer` runs `pnpm dev` with the mock; use the system Chromium. In a cloud
     agent session do not run `playwright install`. In CI run `pnpm exec playwright install chromium`.
     One test: open `/?fixture=first-run`, expect the heading, save a screenshot to
     `app/test-results/`.
  6. Add `app/node_modules`, `app/dist`, `app/test-results` to `.gitignore`. Commit `pnpm-lock.yaml`.
- **Done when**: check passes including the interface steps; the agent has opened the screenshot
  and it shows the heading.

### M0-T3 Tauri shell skeleton

- **Needs**: M0-T2.
- **Spec**: `05-app-and-ui-spec.md` section 3.
- **Files**: `app/src-tauri/{Cargo.toml,build.rs,tauri.conf.json,capabilities/default.json,src/main.rs,src/lib.rs,icons/*}`,
  root `Cargo.toml` (add the member).
- **Do**:
  1. Create the crate `couple-voice` by hand or with `pnpm tauri init`, then make it match the
     spec: identifier, window, `nsis` bundle target, `frontendDist` `../dist`, `devUrl` of the Vite
     server.
  2. One command, `cv_get_state`, returning `{ app_version }` from `CARGO_PKG_VERSION`.
  3. Icons: draw a simple 1024 × 1024 PNG (two overlapping speech bubbles, flat colours) and run
     `pnpm tauri icon`.
  4. This crate cannot be built on Linux here. Read the Tauri 2 sources in
     `~/.cargo/registry/src/` for exact API names instead of relying on memory.
- **Done when**: check passes (the crate is excluded there); M0-T4 proves it builds.

### M0-T4 Continuous integration

- **Needs**: M0-T3.
- **Spec**: architecture section 11.
- **Files**: `.github/workflows/ci.yml`, `docs/validation/README.md`.
- **Do**:
  1. Trigger: `push` (all branches) and `pull_request`. Cancel superseded runs per branch.
  2. Job `linux`: checkout, Rust from `rust-toolchain.toml`, cargo cache, Node LTS, pnpm,
     `cargo install cargo-deny --locked` (cached), Playwright Chromium, `./scripts/check.sh`.
     Upload `app/test-results` as artifact `ui-screenshots`.
  3. Job `windows`: checkout, Rust, cache, Node, pnpm; `cargo test --workspace --exclude couple-voice`;
     `cargo build --release -p cv-probe`; `pnpm install --frozen-lockfile` and `pnpm tauri build`
     in `app`. Upload `target/release/cv-probe.exe` as `cv-probe` and
     `target/release/bundle/nsis/*.exe` as `installer`.
  4. Use the current major version of each action; check each action's releases page rather than
     guessing.
  5. `docs/validation/README.md`: one paragraph on what the folder is for and the file naming
     `H0a-YYYY-MM-DD.md`.
  6. Push and read the run with the commands in architecture section 11. Fix until both jobs pass.
- **Done when**: both jobs green; the run lists artifacts `cv-probe`, `installer`, `ui-screenshots`
  (`gh api repos/{owner}/{repo}/actions/runs/RUN_ID/artifacts --jq '.artifacts[].name'`).

---

## M1. `cv-core` foundations

Goal: the measuring half of the signal path, fully tested.

### M1-T1 Constants, levels, statistics

- **Needs**: M0-T1.
- **Spec**: `03-dsp-spec.md` sections 1, 2.3, 2.5 and 4.5; architecture section 8 (`Clock`).
- **Files**: `crates/cv-core/src/{lib.rs,consts.rs,level.rs,stats.rs,params.rs,clock.rs,util.rs}`.
- **Do**:
  1. `consts` with every named constant of the DSP spec.
  2. `level::rms_db(&[f32])`, `level::peak_db`, `level::db_to_cdb`, `cdb_to_db` with clamping.
  3. `stats::percentile(&mut [f32], q)` (linear interpolation, sorts in place),
     `stats::running_max(&[f32], n) -> Vec<f32>`.
  4. `params::EngineParams`: `Copy`, every field and default of the table in DSP spec 4.5, and
     `clamped()` that forces each field into its range. `params::Preset` (`Strict`, `Balanced`,
     `Relaxed`) with `margins() -> (m_open_db, m_keep_db)`.
  5. `clock::{Clock, MonotonicClock, ManualClock}` as in the architecture contract.
  6. `util::hex_encode`, `util::hex_decode`, and `util::id_hash(&str) -> String` (FNV-1a, 32 bits,
     8 lower-case hexadecimal characters).
  7. `util::utc_iso(secs: u64) -> String` and `util::utc_compact(secs: u64) -> String`: seconds
     since 1970 as `2026-12-14T19:02:00Z` and `20261214-190200`, computed by hand (days to
     year, month, day). No date crate.
- **Done when**: tests cover the level vectors of spec section 10; percentile matches
  `[1,2,3,4] → p50 = 2.5, p25 = 1.75`; empty input returns `NaN` and is documented; a `proptest`
  shows `rms_db` rises by 6.02 ± 0.01 dB when the signal is doubled; `EngineParams::default()`
  equals the table, field by field, and `clamped()` is tested at both ends of two ranges;
  `ManualClock` returns what was set and adds what was advanced; hexadecimal round trip;
  `id_hash("abc")` is `1a47e90b` and `id_hash("")` is `811c9dc5`; `utc_iso` gives
  `1970-01-01T00:00:00Z` for 0, `2000-02-29T00:00:00Z` for 951782400, `2024-02-29T00:00:00Z` for
  1709164800 and `2026-12-14T19:02:00Z` for 1797274920, and `utc_compact(1797274920)` is
  `20261214-190200`. Check passes.

### M1-T2 High-pass filter

- **Needs**: M1-T1.
- **Spec**: DSP spec 2.1.
- **Files**: `crates/cv-core/src/filter.rs`.
- **Do**: `Biquad` with `f64` state, `Biquad::highpass(fc, q, fs)`, `process(&mut self, &mut [f32])`,
  `reset`.
- **Done when**: coefficient test to 1e-9; gain test at 25, 50, 100, 200, 1000 Hz within 0.1 dB
  (measure with a 1-second sine after discarding the first 0.2 s); DC input decays below -100 dBFS
  within 0.5 s. Check passes.

### M1-T3 Noise suppression wrapper

- **Needs**: M1-T1.
- **Spec**: DSP spec 2.2; appendix A1.
- **Files**: `crates/cv-core/src/ns.rs`, `crates/cv-core/Cargo.toml`.
- **Do**: trait `NoiseSuppressor`, `Rnnoise`, `DelayOnly` as in the architecture contract.
- **Done when**: tests show: delay is exactly 480 samples for both (cross-correlation on a voiced
  test signal); zeros in give zeros out; white noise at -35 dBFS comes out at least 10 dB lower
  after 2 seconds; output never contains `NaN`; `reset` makes two runs identical; a test with
  `assert_no_alloc` shows that `Rnnoise::process` does not allocate from its second call on (the
  first call on a thread allocates inside `nnnoiseless`; see architecture section 7). Check
  passes.

### M1-T4 Level report encoding

- **Needs**: M1-T1.
- **Spec**: DSP spec 4.6.
- **Files**: `crates/cv-core/src/report.rs`.
- **Do**: `LevelReport` struct, `encode(&self) -> [u8; 18]`, `decode(&[u8]) -> Option<LevelReport>`.
- **Done when**: the hex test vector of spec section 10 passes both ways; `proptest` round trip;
  `decode` returns `None` for wrong kind, short input, empty input; extra trailing bytes are
  ignored. Check passes.

### M1-T5 Front end of the engine

- **Needs**: M1-T2, M1-T3, M1-T4.
- **Spec**: DSP spec 2.3, 2.4, 4.4 steps 2 to 5 and 10, 4.7.
- **Files**: `crates/cv-core/src/{frontend.rs,telemetry.rs}`.
- **Do**: `FrontEnd::new(ns: Box<dyn NoiseSuppressor>)`;
  `process(&mut self, input: &Frame, norm_offset_db: f32) -> FrontOut` where `FrontOut` holds
  `hp_delayed: Frame`, `ns: Frame`, `levels: FrameLevels` and the `LevelReport` for the frame.
  This is steps 2 to 5 and 10 of the engine's frame, kept separate so that the tools of M2 and M5
  can measure before the gate exists. The engine of M6-T3 is built on it.
  `FrameLevels { peak_db, raw_db, det_db, vad, clipped }`: `raw_db` and `det_db` are `L_raw` and
  `L_det`, after the shift of section 2.4; `peak_db` is not shifted. `telemetry.rs` holds
  `Telemetry` and `EngineCounters` as in DSP spec 4.7; the front end fills the level fields and
  `norm_offset_db`, and its caller fills the rest.
- **Done when**: tests show `prev_max_det_cdb` is the maximum of the previous 4 frames; `seq`
  increments by one; `norm_offset_db = 6` lowers both reported levels by 6.00 dB; the clipped flag
  is set for a frame containing ±1.0; a test with `assert_no_alloc` proves `process` does not
  allocate, with `DelayOnly` from the first frame and with `Rnnoise` after one warm-up frame.
  Check passes.

### M1-T6 Trace files

- **Needs**: M1-T4.
- **Spec**: DSP spec 9.
- **Files**: `crates/cv-core/src/trace.rs`.
- **Do**: `TraceHeader`, `TraceFrame`, `TraceMark`, `TraceWriter<W: Write>`,
  `TraceReader<R: BufRead>`. The header's `params` and `profile_me`, and the payload of a
  `profile` or `params` marker, are kept as `serde_json::Value`: the types they hold arrive in
  later tasks. `TraceMark` has one variant per marker line of the spec. The writer buffers; it is
  used from a non-real-time thread only.
- **Done when**: round-trip test of 1000 frames with reports and one marker of each kind; reader
  rejects a file whose first line is not a `cvtrace` header with version 1; unknown header fields
  and unknown marker kinds are ignored. Check passes.

### M1-T7 Basic signal generators

- **Needs**: M1-T1.
- **Files**: `crates/cv-sim/src/{lib.rs,signal.rs,rng.rs}`.
- **Do**: `rng::Xorshift64` (seeded, no external crate). `signal::sine(freq, amp, n)`,
  `signal::white(amp, n, seed)`, `signal::silence(n)`,
  `signal::frames(&[f32]) -> impl Iterator<Item = Frame>`. The module is not called `gen`,
  because that is a reserved word in the 2024 edition.
- **Done when**: same seed gives identical output; white noise RMS is within 0.2 dB of the
  requested value over 1 second. Check passes.

### M1-T8 Solo statistics and gain advice

- **Needs**: M1-T1.
- **Spec**: DSP spec 3.2, 3.3 and 6 (rules `A-CLIP`, `A-GAIN-LOW`, `A-GAIN-HIGH`, `A-NOISE` and the
  solo check paragraph); `05` section 6 (texts).
- **Files**: `crates/cv-core/src/calib/{mod.rs,steps.rs}`, `crates/cv-core/src/advice.rs`.
- **Do**:
  1. `calib::CalTiming { countdown_ms, silence_ms, normal_ms, loud_ms }` with the defaults of
     DSP spec 3.1. `StepSeries { l_raw, l_det, peak_db, vad, e, r }`: vectors with one entry per
     frame, holding measured levels. `e` and `r` stay empty when there is no partner.
  2. `analyse_silence(&StepSeries) -> StepResult<NoiseStats>` and
     `analyse_talker(&StepSeries, &NoiseStats, normal: Option<&OwnStats>) -> StepResult<OwnStats>`.
     `normal` is `None` for the normal step and the normal step's result for the loud step, which
     needs it for `CAL_LOUD_NOT_LOUDER`. The step's length is the length of the series. A
     `StepResult` holds the statistics plus `errors` and `warnings` as codes. The 300 ms trim
     happens here.
  3. `advice::{Advice, AdviceId, Severity, AdviceAction, AdviceContext, AdviceText}`,
     `advise_solo(&NoiseStats, &OwnStats, &AdviceContext) -> Vec<Advice>` and
     `render(&Advice) -> AdviceText` for the four rules.
- **Why now**: the first hardware check (H0a) already prints these numbers and this advice.
- **Done when**: table-driven tests build level series by hand and hit every row of the check
  tables in 3.2 and 3.3, passing and failing; a series of 1000 frames that repeats 5 frames at
  -30 dB and 15 frames at -45 dB over a -80 dB noise floor gives `p10` = -45 and
  `peak_p10` = -30; one test per
  rule for the condition met and not met; `A-GAIN-LOW` is absent when `raise_db < 2`; no rendered
  text contains `{` or `NaN`. Check passes.

---

## M2. Audio capture and the first hardware check

Goal: prove that capture and level measurement work on the user's real microphones.

### M2-T1 Backend traits and frame assembler

- **Needs**: M1-T1.
- **Spec**: architecture section 8 (`cv-audio`).
- **Files**: `crates/cv-audio/src/{lib.rs,types.rs,assembler.rs,resample.rs}`.
- **Do**:
  1. The traits and structs of the contract. `AudioError` with variants `NoDevice`, `DeviceGone`,
     `OpenFailed`, `UnsupportedFormat`, `Backend(String)`.
  2. `FrameAssembler::new(channels, sample_rate)`; `push(&mut self, interleaved: &[f32], on_frame: impl FnMut(&Frame))`.
     Downmix by averaging channels. If the rate is not 48 000, resample with `rubato::Fft` as in
     appendix A1, mono, `FixedSync::Input`, input chunk `sample_rate / 100`.
  3. Everything is allocated in `new`. `push` must not allocate.
- **Done when**: tests feed chunk sizes 1, 441, 448, 480, 1024 and 4800 and show the output is the
  input sample for sample at 48 kHz mono; stereo with identical channels keeps its level; stereo
  with one silent channel is 6.02 dB lower (documented behaviour); a 1 kHz sine at 44.1 kHz comes
  out at 48 kHz within 0.1 dB and the frame count over 10 s is 1000 ± 1; `assert_no_alloc` test on
  `push`. Check passes.

### M2-T2 File and simulated backends

- **Needs**: M2-T1.
- **Spec**: architecture section 8 (`cv-audio`, test backends).
- **Files**: `crates/cv-audio/src/{file_backend.rs,sim_backend.rs}`.
- **Do**:
  1. `FileBackend` as in the contract. Each input WAV is a capture device. `open_render` writes a
     mono 48 kHz WAV named after the device ID. `volume` reports a range of -34.5 to
     0 dB in steps of 0.5 dB with the level at -6 dB; `set_volume_scalar` stores the new value
     in memory and does not change the samples. A capture stream runs on its own thread, advances
     the `ManualClock` by 10 000 µs per frame and calls `on_frame`. In `Pace::RealTime` it is
     paced as the architecture describes for `SimBackend`.
  2. `SimBackend`, capture side: `new`, `add_input`, `add_output`, `remove_device`,
     `restore_device`, `devices`, `open_capture`, `volume`, `set_volume_scalar`, and the tick
     thread described in the architecture. `open_render` and `open_loopback` return
     `Backend("not implemented")` until M7-T1.
- **Done when**: a test plays a generated 3-second WAV through `FileBackend` and receives 300
  frames whose samples match; a render test writes what it was given; `SimBackend` tests: two
  inputs get their sources' frames with the same `now` on every tick, and `now` rises by exactly
  10 000 µs per tick; `Fast` pace delivers 1000 frames in under 1 second of real time; at
  `RealTime` pace 100 frames take between 0.95 and 1.30 seconds, and after the test thread held
  the backend up for 100 ms (a source closure that sleeps once) no three ticks follow each other
  within 5 ms; `remove_device` makes the sink
  receive `DeviceGone` and after `restore_device` a new stream opens; lowering the input volume
  by 6 dB lowers the delivered level by 6.0 ± 0.1 dB. Check passes.

### M2-T3 Windows backend: devices and capture

- **Needs**: M2-T1.
- **Spec**: architecture section 8; appendix A3 and "API differences".
- **Files**: `crates/cv-audio/src/windows/{mod.rs,cpal_backend.rs}`, `crates/cv-audio/Cargo.toml`.
- **Do**:
  1. Everything under `#[cfg(windows)]`. `cpal`, `windows`, `windows-core` as
     `[target.'cfg(windows)'.dependencies]`.
  2. `CpalBackend::new(clock: Arc<dyn Clock>)`. `devices`: inputs and outputs with ID string,
     name, default flag, default format.
  3. `open_capture`: find the device by ID, `default_input_config()`, build the stream for the
     device's sample format (`f32`, `i16`, `i32`, `u16`; convert to `f32` in the callback), push
     through a `FrameAssembler`, call the sink. The error callback forwards to `on_error`, mapping
     a vanished device to `DeviceGone`.
  4. A `cpal::Stream` must stay alive and may not be `Send` on every platform: keep each stream on
     a small owner thread that parks until `stop` is called.
  5. `open_loopback` and `open_render` return `Backend("not implemented")` for now.
- **Done when**: `./scripts/check-windows.sh` passes; check passes; CI `windows` job builds it.
  Mark in `STATUS.md`: "built, not validated (H0a)".

### M2-T4 Windows input volume

- **Needs**: M2-T3.
- **Spec**: architecture section 8 (volume notes); appendix A3.
- **Files**: `crates/cv-audio/src/windows/volume.rs`.
- **Do**: `volume(id)` and `set_volume_scalar(id, v)` as free functions used by the backend, each
  opening the endpoint on the calling thread. The device ID that `cpal` prints has a host prefix;
  strip it to get the WASAPI endpoint ID (read `DeviceId`'s `Display` implementation in the `cpal`
  source to see the exact form). All `unsafe` blocks carry a one-line safety comment.
- **Done when**: Windows type-check passes; a unit test covers the ID conversion; CI builds.
  "Built, not validated (H0a)".

### M2-T5 `cv-probe devices`, `solo`, `record`

- **Needs**: M1-T5, M1-T8, M2-T2, M2-T3, M2-T4.
- **Spec**: `07-testing-and-validation.md` section 5.1 (report format) and protocol H0a; `05`
  sections 1.7 and 7.
- **Files**: `crates/cv-probe/src/{lib.rs,main.rs,cli.rs,term.rs,cmd_devices.rs,cmd_solo.rs,cmd_record.rs,report.rs}`.
- **Do**:
  1. Structure. `lib.rs` holds everything: `pub async fn run_cli(args: Vec<String>, env: CliEnv) -> i32`.
     `main.rs` only builds the real `CliEnv` and exits with the returned code. `CliEnv` has
     `term: Arc<dyn Term>` and optional overrides that tests set: `audio`, `clock`, `data_dir`,
     `out_dir`, `cal_timing`. `Term` has `print(line)`, `status(line)` (one line that is redrawn,
     for meters), `ask_yes_no(question)`, `wait_enter()` and `next_key()`. `StdTerm` is the real
     one. Tests use a scripted one.
  2. Global options: `--backend windows|file:<wav>[,<wav>…]` (default `windows` on Windows; the
     file backend runs at `Fast` pace), `--mic <part of the name or ID>`, `--data-dir <path>`,
     `--out <folder>` (default the current folder).
  3. `devices`: table of inputs and outputs with index, name, format, input volume in dB and
     percent, and whether "CABLE Input" is present.
  4. `solo`: a 3-second countdown, "Stay quiet" for 5 s, a 3-second countdown, "Talk normally" for
     10 s, with a live one-line meter. Runs `FrontEnd` on every frame, then `analyse_silence`,
     `analyse_talker` and `advise_solo`. Prints and saves the solo report. Time comes from the
     backend's clock, so the file backend can run it at `Fast` pace.
  5. `record --seconds N --wav <path>`: writes the raw microphone to a WAV. Prints a warning that
     the file contains audio and stays on this PC. Not used in any H check.
  6. Exit code 0 on success, 2 on problems the user can fix (no microphone, too quiet), 1 otherwise.
- **Done when**: a test starts the built binary (`CARGO_BIN_EXE_cv-probe`) with
  `--backend file:<wav> solo` on a generated 21-second WAV (white noise at -70 dBFS throughout, a
  1 kHz sine at -26 dBFS added from second 11) and the saved report has noise `n90` raw within
  2 dB of -70, own `p50` raw within 3 dB of -26, "Advice (none)" and "Result OK"; a second WAV
  with the sine at -45 dBFS produces `A-GAIN-LOW` in the report (raise by 6 dB, the room the
  file backend's volume leaves); `devices` with the file backend lists the WAV as a microphone;
  check passes; CI uploads `cv-probe.exe`. Measured during planning with `nnnoiseless` 0.5.2:
  RNNoise passes this tone unchanged and takes the white noise down to about -107 dBFS, so the
  expected numbers hold with the real noise suppressor.

### M2-T6 Hand over H0a (**STOP**)

- **Needs**: M2-T5, M0-T4.
- **Spec**: `07-testing-and-validation.md`, protocol H0a.
- **Do**: confirm the latest CI run on the branch is green and has the `cv-probe` and `installer`
  artifacts. Give the user the H0a steps with the link to the run page. Set `STATUS.md` to
  "waiting for user: H0a".
- **Meanwhile**: M3, M4, M5-T1 to M5-T5, M6-T1 to M6-T6.
- **Done when**: the user's result is filed as `docs/validation/H0a-<date>.md` (what was run, the
  numbers from each solo report, pass or fail against the H0a criteria) and any failure has a line
  under Follow-ups in `STATUS.md`.

---

## M3. Analysis, advice, simulation model

Goal: everything the Advisor computes, proven on synthetic rooms.

### M3-T1 Partner envelope

- **Needs**: M1-T4.
- **Spec**: DSP spec 4.1.
- **Files**: `crates/cv-core/src/envelope.rs`.
- **Do**: `PartnerEnvelope::new(h_ms, release_db_s, stale_ms)`, `push_report`, `value(now) -> EnvOut { e_db, clip_bonus_db, link_ok }`,
  `set_times(...)`. Fixed-capacity storage, no allocation after `new`.
- **Done when**: the two envelope vectors of spec section 10 pass; reordered reports give the same
  maximum; a full window replaces its lowest entry; `link_ok` is true 100 ms after the last
  report, false 110 ms after it and true again on the next report; `assert_no_alloc` test. Check
  passes.

### M3-T2 Listener statistics and lag

- **Needs**: M3-T1, M1-T8.
- **Spec**: DSP spec 3.4 and 3.5.
- **Files**: `crates/cv-core/src/calib/{steps.rs,lag.rs}`.
- **Do**:
  1. `lag::estimate_lag(l_det: &[f32], r: &[f32]) -> i32`, in frames.
  2. `analyse_listener_step(&StepSeries, &NoiseStats) -> StepResult<BleedStats>`: one listener
     step on its own. It estimates the step's lag, pairs frames as the spec says, and returns the
     bleed statistics, the lag and the number of talk frames, with the two checks.
  3. `coupling(normal: &StepSeries, loud: &StepSeries, &NoiseStats, lag: i32) -> Coupling`: the
     coupling block over both listener steps, paired with the final lag.
- **Done when**: the lag test recovers shifts of -2 to +6 frames between a synthetic speech-like
  level series and its copy; table-driven tests hit both rows of the check table, passing and
  failing; two series built with `L_det[k] = E[k + 2] - 20` on every talk frame and lag 1 give all
  four coupling percentiles as -20.0 ± 0.01; the same series analysed with a lag of 4 give
  different percentiles (this guards the pairing); the "not measurable" branch (fewer than 50
  valid frames) gives the fallback value and `measurable = false`. Check passes.

### M3-T3 Derived values, verdict, profile

- **Needs**: M3-T2.
- **Spec**: DSP spec 3.5 (the last three formulas) to 3.8; `05` section 1.4.
- **Files**: `crates/cv-core/src/calib/{derive.rs,profile.rs}`,
  `crates/cv-core/tests/data/profile_example.json`.
- **Do**: `derive(noise, own_normal, bleed_normal, bleed_loud, lag) -> Derived` (both the `det`
  and the `raw` values; the lag is the larger of the two listener steps' lags); `Verdict` and
  `verdict(sep_worst, sep_typ)`; `Profile` and `ProfileHalf` with serde, `schema`, and the
  file-name helper `profile_file_name(my_mic_hash, peer_instance_id, peer_mic_hash)`. Copy
  `docs/plan/reference/profile_example.json` to the test data folder unchanged.
- **Done when**: `derive` tests cover: separable, not separable (`lo > hi`), noise-limited;
  verdict tests at the limits: `sep_worst` 10.0 is `excellent` and 9.9 is not; with `sep_worst`
  below 10, `sep_typ` 12.0 is `good`, 11.9 and 2.0 are `workable`, 1.9 is `poor`; the example
  file deserialises, and `derive` on the statistics of each of its two halves reproduces that
  half's `derived` block within 0.05; a profile with `schema: 2` is rejected with a clear error;
  `profile_file_name("a1b2c3d4", "9d02b7c41e6fa385", "0f9e8d7c")` is
  `a1b2c3d4__9d02b7c41e6fa385__0f9e8d7c.json`. Check passes.

### M3-T4 Remaining advice rules and text

- **Needs**: M3-T3, M1-T8.
- **Spec**: DSP spec 6; `05` section 6.
- **Files**: `crates/cv-core/src/advice.rs` (extend).
- **Do**: `advise(&ProfileHalf, &AdviceContext) -> Vec<Advice>` with every rule of the table, in
  table order, reusing the four rules of M1-T8. `render` for every ID, with the two bodies of
  `A-PLACE`. A shown `need_db` is at least 1.
- **Done when**: one test per rule for the condition met and not met; `A-PLACE` for a `workable`
  half with `sep_typ` 6 gives `need_db` 6 and `factor` 2, and for a `good` half with `sep_worst`
  0 gives `need_db` 10 and `factor` 3; an order test; a text test
  checks that every `{value}` placeholder is filled and that no rendered text contains `{` or
  `NaN`; `A-RECALIBRATE` appears exactly when another returned item has an action. Check passes.

### M3-T5 Simulation model

- **Needs**: M1-T7.
- **Spec**: `appendix-b-simulation.md`; `reference/gate_sim.py` is the model to port.
- **Files**: `crates/cv-sim/src/{speech.rs,room.rs,net.rs,clock.rs}`.
- **Do**:
  1. `speech::SpeechGen`: port of `speech()` in the reference script, at 48 kHz, seeded, with the
     same parameters (utterance length, syllable length, level spread, unvoiced share, talk
     fraction). It is a streaming generator: `next_frame(&mut self, out: &mut Frame) -> bool`,
     true when the frame holds speech. The reference script scales the signal afterwards so that
     its level over the speech parts equals `level_db + loud_db`; a stream cannot, so measure the
     scale factor once over a 10-minute run and store it as a constant. The level test below
     guards it. `loud_db` is added after that scaling, so a loud step really is louder.
  2. `room::Room::new(coupling_db, rt60_s, drr_db, delay_ms, seed)`: a sparse impulse response:
     one direct tap, plus 64 taps at random delays between 2 and 500 ms after it with gains
     `N(0,1) · exp(-6.908 · t / rt60)`, the tail scaled for the requested direct-to-reverberant
     ratio, the whole response scaled so its energy equals `10^(coupling_db/10)`.
     `Room::apply(&[f32]) -> Vec<f32>`.
  3. `net::NetModel { base_ms, jitter_ms, loss, seed }`: for each report gives an arrival time or
     drops it. Jitter is exponential.
  4. `clock::Skew { ppm }` for the output queue tests.
- **Done when**: over the frames for which `next_frame` returned true, in a 3-minute run: the
  RMS level is within 1 dB of the request, the median frame level is 2 to 5 dB below the request
  (the reference gives 3 dB), and the spread between the median and the 10th percentile is
  between 8 and 20 dB; with `loud_db` 8 the RMS level is 8 ± 1 dB higher; room energy test
  (white noise in, level out equals coupling ± 0.5 dB); net model statistics test. Check passes.

### M3-T6 Two-PC world and simulated calibration

- **Needs**: M3-T4, M3-T5, M1-T5.
- **Spec**: DSP spec 3; `appendix-b-simulation.md` (what is modelled, and the reference values).
- **Files**: `crates/cv-sim/src/{duplex.rs,calib_sim.rs}`, `crates/cv-sim/tests/calibration.rs`.
- **Do**:
  1. `duplex::Duplex`: two microphones in one room.
     `DuplexConfig { coupling_ab_db, coupling_ba_db, own_a_db, own_b_db, noise_db, loud_db, rt60_s, seed }`
     with defaults -18, -18, -26, -26, -68, +8, 0.4, 0. `Talk { Silent, Normal, Loud, Free }`:
     `Normal` and `Loud` are continuous speech for calibration steps (talk fraction 0.9), `Free`
     is conversation (talk fraction 0.35, with the 2-second louder bursts of the reference
     script). `set_talk(a, b)`. `next(&mut self, mic_a: &mut Frame, mic_b: &mut Frame) -> Truth`
     advances both microphones by one frame: own speech, plus the other's speech through the
     `Room`, plus noise. `Truth` holds, for each microphone, the level of the clean own speech
     and the level of the bleed alone in that frame; the metrics of M6-T6 are computed from it.
     It streams with constant memory.
  2. `duplex::shared(duplex) -> Shared { source_a, source_b, talk, truth }`: two closures of type
     `Box<dyn FnMut(Micros, &mut Frame) + Send>` (the shape `SimBackend` takes), a handle that
     changes who talks from another thread, and a log of the `Truth` of every frame. The first
     closure advances the world and keeps the second microphone's frame for the second closure.
  3. `calib_sim::calibrate(&mut Duplex, &NetModel, timing, forced_w_ms: Option<u32>) -> Profile`:
     two virtual PCs without any backend or network. For each calibration step, take both
     microphones' frames from the `Duplex`, run each through `FrontEnd` (with `DelayOnly`),
     exchange reports through `NetModel`, feed `PartnerEnvelope`, collect `StepSeries` (with `e`
     and `r`), and run the analysis into a `Profile`. With `forced_w_ms`, the pairing and the
     profile use that wait time instead of the one from the measured lag; the scenario tests of
     M6-T6 need this.
- **Done when**: for coupling -35, -25, -18, -12 and -8 dB with the default net model: `c_p98` is
  within 3 dB of the configured coupling; `sep_typ` and `sep_worst` fall as coupling rises;
  verdicts are `excellent`, `good`, `good` or `workable`, `workable`, `workable` or `poor`
  respectively (record the actual numbers in the test as comments; the reference model gives
  `sep_typ` 28.6, 19.0, 12.1, 6.1 and 2.1 and `sep_worst` 15.7, 5.7, -1.3, -7.3 and -11.3); at
  -18 dB the loud step's bleed `p95` is 8 ± 2 dB above the normal step's (this guards that the
  loud step really is louder); the estimated lag is 0 or 1 frame; with the net model set to 60 ms
  base delay the lag estimate is at least 5 frames, `w_ms` is 60 and `A-LINK-SLOW` is produced;
  the two closures of `shared` return the same frames as a `Duplex` with the same seed driven
  directly. Check passes.

---

## M4. Networking

Goal: two copies find, trust and talk to each other. All of it is tested on Linux over localhost.

### M4-T1 Identity and trust store

- **Needs**: M0-T1.
- **Spec**: `04-network-protocol.md` section 2; architecture section 9.
- **Files**: `crates/cv-net/src/{lib.rs,identity.rs,trust.rs,error.rs}`.
- **Do**: `Identity` as in the contract, stored as hexadecimal text. `TrustStore::load(path)`,
  `is_trusted(&fingerprint)`, `add`, `remove`, `list`, atomic save.
- **Done when**: creating twice gives different fingerprints; load after create gives the same
  one; a corrupt file gives an error, never a silent new identity; trust store round trip. Check
  passes.

### M4-T2 Control message types

- **Needs**: M3-T3.
- **Spec**: `04` sections 5.1 to 5.3.
- **Files**: `crates/cv-core/src/control.rs`.
- **Do**: `ControlMsg` enum with serde, tag `t`, snake_case, for the session, pairing and
  calibration messages. `HelloInfo` with the `trusted` flag. `StepSummary`, tagged by kind:
  `noise` (`NoiseStats`), `own` (`OwnStats`) or `bleed` (`BleedStats`). `cal_summary` carries a
  `ProfileHalf`. `to_line()` and `from_line()`. The five `check_*` messages of section 5.4 are
  added by M9-T2.
- **Done when**: every message round-trips; a line with an unknown `t` gives `Ok(None)`; unknown
  fields are ignored; a line over 64 kB is an error. Check passes.

### M4-T3 Node and link

- **Needs**: M4-T1, M4-T2.
- **Spec**: `04` section 4, 5 (framing), 6; appendix A2.
- **Files**: `crates/cv-net/src/{node.rs,link.rs,tls.rs}`, `crates/cv-net/tests/link.rs`.
- **Do**: as in the contract. `tls.rs` holds the certificate verifier from appendix A2 and the one
  `#[allow(deprecated)]` for the `ring` provider, with a comment. The control stream is read by a
  task into a channel so `recv_control` never loses a line. `Link` implements `ControlChannel`.
- **Done when**: tests with two nodes on `127.0.0.1`: fingerprints seen on each side equal the
  other's identity; 100 control messages arrive in order; 500 reports sent at 10 ms intervals
  arrive with at least 99% delivery; while reports flow both ways, the UDP bytes sent per second,
  from `quinn`'s connection statistics (`stats().udp_tx.bytes`), stay under 7000 in each direction
  (measured during planning: about 5700, which is 56 bytes per report); `closed()` resolves on
  both sides after `close`. Idle time-out: dropping a `quinn` endpoint closes its connections at
  once, so a silent death is made with a relay. The test puts a small UDP relay task between the
  two nodes (one socket, forwarding each datagram to the other side), stops the relay, and
  expects `closed()` on both sides with the idle time-out as the reason, 4 to 7 seconds later.
  The file runs in under 30 s. Check passes.

### M4-T4 Pairing

- **Needs**: M4-T3.
- **Spec**: `04` section 5.2; architecture section 8 (`ControlChannel`, `PairingSession`).
- **Files**: `crates/cv-net/src/pairing.rs`.
- **Do**: pure functions `commit(nI, fpI, fpR)`, `code(fpI, fpR, nI, nR)`; async
  `pair_initiator` and `pair_responder` over any `ControlChannel`, returning a `PairingSession`
  as in the contract. For tests, an in-memory pair of `ControlChannel`s built on two tokio
  channels.
- **Done when**: the test vector passes. On the in-memory channels with paused tokio time: two
  honest sides get the same code; a responder that receives a reveal not matching the commit
  fails; `accept: false` from either side fails both; nothing happening for 120 s fails both.
  One test runs the honest case over a real `Link` on localhost. Check passes.

### M4-T5 Discovery

- **Needs**: M4-T1.
- **Spec**: `04` section 3; appendix A2.
- **Files**: `crates/cv-net/src/discovery.rs`.
- **Do**: as in the contract. Filter out the own `id`. IPv4 only. Debounce repeated `Found` for
  the same ID and address.
- **Done when**: unit tests cover TXT building and parsing; an integration test starts two
  `Discovery` instances and expects each to find the other within 5 s, but passes with a printed
  "multicast unavailable, skipped" when the daemon cannot start or nothing resolves and the
  environment variable `CV_REQUIRE_MDNS` is not `1`. Check passes.

### M4-T6 Peer manager

- **Needs**: M4-T3, M4-T4, M4-T5.
- **Spec**: `04` sections 4 (who dials, stay disconnected), 5.1, 7, 8; architecture section 8
  (`PeerConfig`, `PeerCommand`, `PeerEvent`, `PeerHandle`).
- **Files**: `crates/cv-net/src/peer.rs`, `crates/cv-net/tests/peer.rs`.
- **Do**: one async task that owns the `Node`, the `TrustStore`, `Discovery` when enabled, and at
  most one active `Link`. It implements: the hello exchange with the `trusted` flag and the
  version check; message gating until both sides trust; ping and pong; the four dialling rules
  (Connect, at start, on discovery, after a drop with back-off); the stay-disconnected rule; the
  duplicate-link rule; `bye` with its three reasons; the pairing rate limit. It stores the
  partner's address and `last_seen_utc` on every successful link, and sends `PeerEvent::Trusted`
  at start and whenever the trust store changes. Reports from a trusted partner are stamped with
  `clock.now()` when read and pushed into the report sink; `ReportSender::send` hands a report to
  the link without blocking.
- **Done when**: two managers on localhost, discovery off, each on a fixed free port that the
  test chose: first contact (one `Connect`) produces the same code on both, and after both
  accept, `Connected`; a restart of either one on the same port reconnects without pairing and
  without a command (at-start dial); `Forget` on one side, then `Connect` from the other, asks
  both for pairing again (one-sided trust); two managers whose trust stores were filled
  beforehand connect at start without pairing; killing one side gives `Disconnected` with
  `will_retry` true on the side with the smaller ID and false on the other, and the link returns
  when the killed side starts again; after `Disconnect` on one side neither redials, and
  `Connect` brings the link back; reports flow only after trust, and each arrives with the clock
  value of its arrival; `Trusted` lists the partner with a `last_seen_utc`. All with short timers
  so the file runs in under 40 s. Check passes.

---

## M5. Two-PC measurement

Goal: the user measures the real room with `cv-probe`. This decides the default constants.

### M5-T1 Config, data folder, profile store, parameters

- **Needs**: M3-T3.
- **Spec**: architecture section 9; `05` sections 1.2 (first-run settings) and 1.4.
- **Files**: `crates/cv-app/src/{lib.rs,config.rs,store.rs,params.rs,error.rs}`.
- **Do**: `Config` with `schema`, load with defaults, atomic save, corrupt file → reset with the
  notice code `CONFIG_CORRUPT`. `ProfileStore::load(my_mic, peer, peer_mic)`, `save`, `list`.
  `ChainSettings { preset, ns_enabled, gate_enabled, bypass, out_gain_db, stale_policy, out_queue_frames, overrides }`,
  where `out_gain_db` is an `Option<f32>` and `Overrides` is a struct of `Option`s, one per field
  named in `05` section 2.1. `Settings { autostart, close_to_tray, port }`.
  `params_for(profile_me: Option<&ProfileHalf>, chain, norm_offset_db) -> EngineParams` as
  specified.
- **Done when**: tests for the first-run defaults, round trip, corrupt file, preset mapping (each
  preset picks the right percentile and margins), override precedence, `out_gain_db` (`None`
  gives the calibrated value, and 0 without a profile; a number replaces it), stale policy
  choosing `t_block`, and no profile giving `calibrated = false` and `partner_aware = false`;
  `params_for` on the `me` half of `reference/profile_example.json` with the Strict preset gives
  `t_noise_db` -74.4, `t_static_db` -32.6, `c_hi_db` -18.3, `w_ms` 20 and `out_gain_db` 6.1.
  Check passes.

### M5-T2 Monitor runner

- **Needs**: M5-T1, M1-T5, M2-T2, M3-T1, M4-T6.
- **Spec**: architecture sections 6 and 7; `05` section 1.9 (the trace queue).
- **Files**: `crates/cv-app/src/runner.rs`, `crates/cv-app/tests/{runner.rs,no_alloc.rs}`.
- **Do**: `Runner::start(RunnerDeps { audio, input_id, ns, peer }) -> Result<RunnerHandle, AppError>`,
  where `ns` is a `Box<dyn NoiseSuppressor>` and `peer` an optional `PeerHandle`. The capture sink
  owns a `FrontEnd` and a `PartnerEnvelope`. Per frame it drains the partner-report ring,
  computes `E` and `r`, pushes its own report and a `Telemetry` (gate fields at their defaults
  for now), and unparks the sender thread. While the trace flag is set it also pushes a
  `TraceItem` with the frame's levels and the reports it drained. The sender thread forwards
  reports to the `ReportSender`. Queues as in the architecture table. `RunnerHandle` gives the
  telemetry consumer, the trace consumer, `set_tracing`, `set_norm_offset_db` and `stop`.
- **Done when**: a test with one `SimBackend` at real-time pace (input `a-mic`: a 1 kHz sine at
  -20 dBFS; input `b-mic`: silence), two peer managers on localhost whose trust stores were filled
  beforehand, and `DelayOnly`: within 2 seconds runner B's telemetry shows `e_db` and `r_db`
  within 0.1 dB of runner A's `det_db`, with `link_ok`; after runner A stops, B's `link_ok` turns
  false within 200 ms and `e_db` falls; with tracing on, B's trace items hold A's reports with
  consecutive `seq` numbers; `assert_no_alloc` on the sink's `on_frame` with tracing on and off.
  The file runs in under 20 s. Check passes.

### M5-T3 Calibration orchestrator

- **Needs**: M3-T4, M3-T6, M4-T2.
- **Spec**: `04` section 5.3; `05` sections 1.5 and 2.2; DSP spec 2.4 and 3.
- **Files**: `crates/cv-app/src/calibration.rs`, `crates/cv-app/tests/calibration_flow.rs`.
- **Do**: `Orchestrator`, a state machine without I/O. Inputs: `on_command(CalCommand, now)`,
  `on_control(&ControlMsg, now)`, `on_telemetry(&Telemetry)`, `on_tick(now)`, `on_link_lost(now)`.
  Each returns a list of `CalAction`: `Send(ControlMsg)`, `State(CalibrationState)`,
  `Notice(code)`, `ForceGateOpen(bool)`, `ResetOffset` (set `norm_offset_db` to 0 and note the
  volume), `RestoreOffset`, `Mark(TraceMark)`, `Finished(Box<Profile>)`. It covers both roles
  (host and guest), the countdown and recording times from `CalTiming`, collecting `StepSeries`
  from measured levels (buffers allocated once; both listener series are kept until the coupling
  is computed), the analysis after each step, the host's decision after a failed step (retry,
  continue anyway, cancel), abort with its reasons, the time-out, and building the profile from
  its own half and the partner's `cal_summary`.
- **Done when**: tests on virtual time, with no network and no audio backend, and
  `CalTiming { countdown_ms: 300, silence_ms: 2000, normal_ms: 6000, loud_ms: 6000 }`. Two
  orchestrators are fed from a `cv_sim::duplex::Duplex` through two `FrontEnd`s and
  `PartnerEnvelope`s; their messages reach each other after 5 ms; a small driver makes each
  virtual person talk when their orchestrator says `recording` with `i_talk`. Cases: all five
  steps at coupling -18 dB end with mirrored profiles (each side's `me` equals the other's
  `partner`), a verdict, and the trace marks of DSP spec 9 in order; `ResetOffset` comes before
  the first step on both sides; the guest declines (`aborted` with `declined` and the notice
  `CAL_DECLINED` on the host); the silence step fails with `CAL_NOT_SILENT`, only the host's
  state has `i_decide`, and the retry succeeds; `CAL_LISTENER_NOT_SILENT` followed by "continue
  anyway"; the link drops in the middle of a step (`aborted` with `link_lost`, and
  `RestoreOffset`); the partner never answers (`CAL_TIMEOUT`). The file runs in under 20 s. Check
  passes.

### M5-T4 Controller, part 1: devices, link, calibration

- **Needs**: M5-T2, M5-T3, M1-T8.
- **Spec**: `05` sections 1.1 to 1.5, 1.7, 1.9 (traces) and 2; architecture sections 8 (`cv-app`)
  and 10 (logging); DSP spec 9 (trace markers).
- **Files**: `crates/cv-app/src/{app.rs,state.rs,command.rs,devices.rs,solo.rs,trace_task.rs,logging.rs}`;
  a new crate `crates/cv-rig/{Cargo.toml,src/lib.rs,tests/two_pc.rs}`.
- **Do**:
  1. `logging::init(data_dir)` as in architecture section 10, with the 200-line ring.
  2. `App::start(AppDeps) -> AppHandle`: the startup sequence of `05` section 1.2 and the
     controller task. It first takes the instance lock (`instance.lock` in the data folder, held
     with `std::fs::File::try_lock`); when another copy holds it, `start` fails with
     `ALREADY_RUNNING`. `AppState` with every field of section 2.1; fields whose features arrive in
     later tasks keep their idle values. `me.port` is the port really bound. `link`, `peers`
     (from `PeerEvent::Trusted`), `session.rtt_ms` and `session.reports_lost_pct` are live from
     this task on. `chain.effective` holds the parameters the runner last received.
     `UiSink::state` at most 10 times a second, `Meters` 30 times a second while a stream runs,
     and `Notice`s.
  3. Commands handled in this part: `set_name`, `refresh_devices`, `select_input`, `set_mode`
     (`off` and `monitor`; `process` answers with `CABLE_MISSING` until M7-T3), `connect`,
     `disconnect`, `forget_peer`, `pair_answer`, `start_calibration`, `cancel_calibration`,
     `cal_retry_step`, `cal_continue_anyway`, `cal_answer`, `run_solo_check`, `cancel_solo_check`,
     `start_trace`, `stop_trace`. Any other command answers with the notice `NOT_AVAILABLE`.
  4. Stream supervision and the device poll (section 1.3). The volume poll and `norm_offset_db`.
     Profile loading by microphone pair, the `device_changed` and `mode_changed` messages, advice
     from the profile.
  5. The controller feeds the `Orchestrator` and carries out its actions. On `Finished` it saves
     the profile.
  6. The trace task: on `start_trace` it writes the header, sets the runner's trace flag, turns
     the `TraceItem`s into frame lines, and writes the marker lines (`cal_begin`, `step_begin`,
     `step_end`, `cal_end`, `profile`, `params`).
  7. Crate `cv-rig` (`publish = false`; depends on `cv-app`, `cv-audio`, `cv-net`, `cv-sim`): two
     virtual PCs in one process, for the tests of this and later tasks.
     `Rig::new(RigConfig { coupling_db, seed, cal_timing, pace })` builds one `ManualClock`, one
     `SimBackend` with inputs `a-mic` and `b-mic` fed by `cv_sim::duplex::shared` and outputs
     `a-phones` and `b-phones`, two temporary data folders, two free ports chosen once (so a
     restarted copy binds the same port), and `deps_a()` and `deps_b()` (discovery off,
     `DelayOnly`). It also has `RecordingUi` (a `UiSink` that keeps the latest state and every
     notice, counts emissions and offers `wait_for(predicate, timeout)`), `VirtualUsers` (a task
     that reads both states and makes each virtual person talk, normally or loudly, exactly when
     their screen says so, in the calibration and in the solo check), and `pair()` (sends
     `connect` with B's address to A and answers the code on both sides).
- **Done when**: tests in `cv-rig` at real-time pace with
  `CalTiming { countdown_ms: 300, silence_ms: 2000, normal_ms: 6000, loud_ms: 6000 }` (in the
  reference model a 6-second step never has less than 2.2 s of speech; the limit is 1.8 s):
  first run → `select_input` → mode `monitor`, and meters arrive; two controllers pair and
  calibrate at coupling -18 dB, both reach `profile` with a verdict, the two saved profile files
  mirror each other, `c_p98` is within 4 dB of -18 and `lag_ms` is 20 or less on both; a trace
  recorded across that calibration holds the six kinds of marker and reads back with
  `TraceReader`; after a restart of B with the same data folder and port the link comes back
  without pairing and without a command, and the profile is loaded; removing the simulated
  microphone gives `AUDIO_DEVICE_GONE` and restoring it brings the stream back without a command;
  lowering A's simulated input volume by 6 dB brings `chain.effective.norm_offset_db` to -6
  within 2 s; the solo check on one controller with no partner ends in `done` with the noise
  level within 3 dB of the rig's noise level and `own_p50_db` between 0.5 and 5.5 dB below the
  rig's voice level (the median frame of the speech model is 3 dB below its level); `peers` lists
  the partner after pairing; a second controller started on A's data folder fails with
  `ALREADY_RUNNING`; state emissions never exceed 10 per second; `logs/cv.log` exists. The file
  runs in under 90 s. Check passes.

### M5-T5 `cv-probe pair`, `calibrate`, `status`, `trace`

- **Needs**: M5-T4, M2-T5.
- **Spec**: `07` section 5.2 and protocol H0b; `05` sections 5 (Calibrate texts) and 7.
- **Files**: `crates/cv-probe/src/{cmd_pair.rs,cmd_calibrate.rs,cmd_status.rs,cmd_trace.rs,app_term.rs}`,
  `crates/cv-probe/tests/two_copies.rs`.
- **Do**: each command starts the controller with a `UiSink` that prints to the `Term`
  (`app_term.rs`), sends commands and follows the state. Everything it prints comes from
  `AppState` and notices; `cv-probe` computes nothing itself. `CliEnv` gains more overrides for
  tests: `port`, `enable_discovery`, `noise_suppressor`, and `on_state`, a hook through which the
  rig's virtual users follow the screen. A copy that starts dials its trusted partner on its own
  (`04` section 4), so every command after `pair` finds the partner without help.
  1. `pair [--connect <host[:port]>]`: shows the copies found, connects (on its own when exactly
     one is found, or to the given address), shows the code, asks "Do both PCs show this number?
     [y/n]". Without `--connect` and with nobody found it waits for the other PC to connect.
  2. `calibrate`: needs a trusted partner that runs `cv-probe calibrate` or the app. Shows the
     checklist. The host starts with Enter; the other side is asked "Start the microphone test
     with <name>? [y/n]". Runs the steps with large text prompts, a countdown and a live meter.
     Prints results and advice for this PC from `profile` and `advice`. Writes the calibration
     report and a trace of the whole session.
  3. `status`: link state, round-trip time, both microphones' live levels, for 10 seconds. A
     hidden `--seconds N` exists for tests.
  4. `trace --minutes N`: records a trace while both talk normally. A hidden `--seconds N` exists
     for tests.
- **Done when**: an in-process test builds a `cv_rig::Rig` and runs `run_cli` on two tasks with
  scripted terminals: `pair --connect 127.0.0.1:<B's port>` for A and `pair` for B, both
  answering `y`; then `calibrate` on both (A presses Enter, B answers `y`) with the rig's virtual
  users. Both exit with 0, both report files exist, and the separation and coupling numbers that
  A's report gives for its own microphone equal the ones B's report gives for its partner;
  `status --seconds 2` prints a connected link and a round-trip time; `trace --seconds 3` writes
  a file that `TraceReader` accepts and that holds partner reports. The file runs in under 120 s.
  Check passes; CI uploads the new `cv-probe.exe`.

### M5-T6 Hand over H0b (**STOP**)

- **Needs**: M5-T5; H0a passed.
- **Spec**: `07`, protocol H0b and gate G1.
- **Files**: `docs/plan/STATUS.md`.
- **Do**: confirm the latest CI run on the branch is green and has the `cv-probe` artifact. Give
  the user the H0b steps, word for word, with the link to the run page. Ask for both calibration
  reports and every trace file. Set `STATUS.md` to "waiting for user: H0b".
- **Meanwhile**: M6-T1 to M6-T6.
- **Done when**: the user has the steps and the link, and `STATUS.md` says what is being waited
  for.

### M5-T7 Take in the H0b results

- **Needs**: the user's files from H0b.
- **Spec**: `07`, protocol H0b (pass criteria) and gate G1; `appendix-b-simulation.md`, last
  section.
- **Files**: `testdata/traces/H0b-*.cvtrace`, `docs/validation/H0b-<date>.md`,
  `docs/plan/appendix-b-simulation.md`, `09-decisions.md` (answers to Q1, Q2, Q3 and Q8), and
  `03-dsp-spec.md` only if a constant changes.
- **Do**:
  1. Check that the traces hold no audio (they cannot, by format) and commit them.
  2. Write the validation note: per microphone pair, the measured noise, own level, bleed,
     coupling percentiles, separation, lag, and pass or fail against the H0b criteria.
  3. Compare with the simulation's assumptions and fill in the "real versus simulated" table of
     appendix B: is the spread between `c_p50` and `c_p98` close to the simulated 5 dB? Is the
     spread of own-speech level similar?
  4. Present gate G1 to the user with a recommendation.
- **Done when**: the note is committed and the user has answered G1.

---

## M6. Engine core

Goal: the gate, proven in simulation and on recorded traces. No Windows code.

### M6-T1 Gate logic

- **Needs**: M3-T1.
- **Spec**: DSP spec 4.2 and the gate rows of section 10.
- **Files**: `crates/cv-core/src/gate.rs`, `crates/cv-core/tests/gate_vector.rs`,
  `crates/cv-core/tests/data/gate_vector.json`.
- **Do**: `GateLogic::new()`,
  `step(&mut self, l_db: f32, env: &EnvOut, p: &EngineParams) -> GateStep { open, reason, partner_active, t_open_db }`.
  A direct translation of the pseudo-code, with no state beyond what the pseudo-code has. Copy
  `docs/plan/reference/gate_vector.json` to the test data folder unchanged.
- **Done when**: the four short gate vectors of spec section 10 pass. The long vector passes: for
  each of its 6000 frames, `step` with `l_db = l_cdb / 100`, `e_db = e_cdb / 100`, no clip bonus,
  `link_ok = true` and the file's parameters returns the state in `open_partner` when
  `partner_aware` and `calibrated` are set, and the state in `open_static` when `partner_aware` is
  off. The closed reason is tested for each of its three values. Check passes.

### M6-T2 Gain stage and limiter

- **Needs**: M1-T1.
- **Spec**: DSP spec 4.3.
- **Files**: `crates/cv-core/src/gain.rs`.
- **Do**: `GainStage::new()` and
  `process(&mut self, frame: &mut Frame, open: bool, partner_active: bool, p: &EngineParams) -> bool`,
  which applies the gate gain ramp, the output gain and the limiter, in that order, sample by
  sample, and returns the `silent` flag.
- **Done when**: tests: attack reaches 1.0 in exactly `attack_ms`; release reaches the floor in
  `release_ms`, and in `release_partner_ms` when flagged; `range_db = -80` gives exact zeros;
  `range_db = -24` gives a floor of 0.0631 ± 0.0005; the limiter keeps a +6 dB overshoot at or
  under 0.891 and recovers; the `silent` flag is right for zeros, for -75 dBFS noise and for
  -60 dBFS noise. Check passes.

### M6-T3 Engine

- **Needs**: M6-T1, M6-T2, M1-T5.
- **Spec**: DSP spec 4.4, 4.5, 4.7; architecture section 8 (`Engine`).
- **Files**: `crates/cv-core/src/engine.rs`, `crates/cv-core/tests/no_alloc.rs`,
  `crates/cv-core/benches/engine.rs` (optional).
- **Do**: the engine as specified, built from `FrontEnd`, `PartnerEnvelope`, `GateLogic` and
  `GainStage`: bypass, the delay line for `w_ms` 10 to 60, parameter changes that take effect at
  a frame boundary without clicks (a change of `w_ms` refills the delay line with a 10 ms fade),
  counters, and `late_raises`.
- **Done when**: tests: total delay equals `480 + w_ms·48` samples (an impulse through bypass and
  through an open gate); identical inputs give bit-identical outputs across two runs; changing
  `w_ms` during a tone produces no sample-to-sample jump above 0.1; `assert_no_alloc` over 1000
  frames including `push_report` and `set_params`; a test or benchmark prints the cost per frame.
  Check passes.

### M6-T4 Output queue

- **Needs**: M1-T1.
- **Spec**: DSP spec 5.
- **Files**: `crates/cv-core/src/outq.rs`.
- **Do**: `OutputQueue::new(target_frames) -> (OutProducer, OutConsumer)` on `rtrb`.
  `OutProducer::push(&OutFrame)`, `OutConsumer::fill(&mut [f32])`, `OutConsumer::counters()`.
- **Done when**: tests drive producer and consumer with simulated clocks: equal rates for 10
  minutes give zero events; render 100 ppm slow with the gate closed half the time gives silent
  drops only (about 6 in 10 minutes); render 100 ppm fast, same signal, gives silent inserts
  only; a continuous tone for 10 minutes with render 300 ppm slow gives splices (between 5 and
  25) and no underruns, and the spliced output has no sample-to-sample jump above 0.2; the same
  tone with render 300 ppm fast gives underruns, each followed by priming, and no splice; a
  stalled producer gives one underrun and recovers; random
  callback sizes from 64 to 2048 samples keep all invariants (`proptest`); `fill` does not
  allocate. Check passes.

### M6-T5 Trace replay

- **Needs**: M6-T1, M1-T6, M2-T5, M5-T1.
- **Spec**: DSP spec 9; `05` section 1.4 (`params_for`).
- **Files**: `crates/cv-core/src/trace.rs` (extend), `crates/cv-core/tests/trace_replay.rs`,
  `crates/cv-probe/src/cmd_replay.rs`.
- **Do**: `replay(reader, &EngineParams) -> ReplayResult` with the engine's counters and the gate
  state per frame. `cv-probe replay <file> [--preset strict|balanced|relaxed] [--set key=value]…`
  builds the parameters with `cv_app::params_for` from the trace's own profile (the latest
  `profile` marker, or `profile_me` in the header; without either it uses the header's `params`),
  prints the counters and, when the trace has `step_begin` and `step_end` markers, the share of
  frames open in each step.
- **Done when**: a trace written from a simulated session replays to exactly the gate sequence
  the live logic produced; with real traces in `testdata/traces/`, a test replays each one that
  holds a calibration, with the parameters of its own profile, and asserts that during a step
  where only the partner talks (`i_talk` false, not `silence`) the gate is open for less than 2%
  of frames with the Strict preset. If no real traces exist yet, that test prints a message and
  passes. Check passes.

### M6-T6 Simulation acceptance

- **Needs**: M6-T3, M6-T4, M3-T6.
- **Spec**: `07` section 3 (scenarios and thresholds); `appendix-b-simulation.md`.
- **Files**: `crates/cv-sim/src/{scenario.rs,metrics.rs}`, `crates/cv-sim/tests/gate_acceptance.rs`,
  `scripts/check.sh`.
- **Do**: port `make_world` and `evaluate` of the reference script onto the real code: calibrate
  with `calib_sim` (with the scenario's `w_ms` forced, except in S11), then run 180 simulated
  seconds of `Talk::Free` conversation from a `Duplex` through two `Engine`s with `NetModel`
  between them, and compute the metrics from the world's `Truth`. One test per scenario row. Add
  `cargo test -p cv-sim --release` to `check.sh`.
- **Done when**: every scenario meets its thresholds on the mean of seeds 0, 1 and 2; the test
  prints a table in the format of appendix B, next to the reference values that `07` section 3
  lists; the whole file runs in under 60 s in release mode.
  If a threshold cannot be met, stop and follow the rule on thresholds in `AGENTS.md`. Check
  passes.

### M6-T7 Tuning on real traces

- **Needs**: M6-T5, M6-T6, M5-T7.
- **Spec**: DSP spec 4.5 (presets) and 9 (replay); `appendix-b-simulation.md`.
- **Files**: `docs/validation/tuning-<date>.md`; `03-dsp-spec.md`, `crates/cv-core/src/consts.rs`
  and `09-decisions.md` only if a default changes.
- **Do**: replay the H0b traces under the three presets and a sweep of `h_ms` (80, 120, 150, 250)
  and `hold_partner_ms` (0, 40, 80). Per trace, report the share of frames open while only the
  partner talked, and the share of the user's own speech frames that were open. In the
  calibration part of a trace the markers say who talked; in free conversation use each side's
  active limit from the profile. Propose defaults. Change a default only with a decisions entry
  that shows the numbers.
- **Done when**: the tuning note is committed; defaults are confirmed or changed; if any changed,
  M6-T6 still passes.

---

## M7. Mic chain without the interface

Goal: prove in a real Discord call that the gate removes the echo.

### M7-T1 Render and loopback

- **Needs**: M2-T2, M2-T3, M6-T4.
- **Spec**: architecture section 8 (`cv-audio`: Windows notes and `SimBackend`); appendix A3.
- **Files**: `crates/cv-audio/src/windows/cpal_backend.rs`, `crates/cv-audio/src/sim_backend.rs`.
- **Do**:
  1. Windows `open_render`: 48 kHz, 2 channels, `f32`. The callback calls `RenderSource::fill`
     into a mono buffer allocated beforehand (largest callback: 4800 frames; larger requests are
     served in pieces) and copies it to both channels.
  2. Windows `open_loopback`: an input stream built on an output device, same path as capture.
  3. `SimBackend`: `open_render`, `open_loopback`, `rendered`, `set_render_ppm` and `route` as in
     the contract.
- **Done when**: the Windows type-check passes; `SimBackend` tests at `Fast` pace: a tone goes
  from a capture device through an `OutputQueue` to a render device that is 200 ppm slow
  (`set_render_ppm` with -200) for 5 simulated minutes without underruns, and `rendered` holds
  the tone; with the device 200 ppm fast the queue reports underruns instead; a `route` to an
  input with
  20 ms delay and -6 dB arrives in that input's frames 20 ms later and 6.0 ± 0.1 dB lower; a
  `route` to a loopback is heard by a loopback stream on that output. Check passes. The Windows
  part is "built, not validated (H1)".

### M7-T2 Full runner

- **Needs**: M7-T1, M6-T3, M5-T2.
- **Spec**: architecture sections 6 and 7; `05` sections 1.1 and 1.3.
- **Files**: `crates/cv-app/src/runner.rs`, `crates/cv-app/tests/{runner.rs,no_alloc.rs}`.
- **Do**: replace the monitor internals with `Engine`. Add the render side:
  `RunnerHandle::start_render(output_id)` opens the device with an `OutConsumer`, the sink pushes
  `OutFrame`s, and `stop_render` closes it. Neither restarts capture. Parameters arrive through
  the params queue (`set_params`).
- **Done when**: tests with `SimBackend`: starting and stopping render keeps the capture frame
  counter continuous; with the gate disabled a tone passes from `a-mic` to `a-cable` 30 to 60 ms
  late (expected 40 ms: the engine's 30 ms, and one tick in the queue, because the simulated
  sound card plays a frame one tick after it was pushed); `set_params` with bypass takes effect
  within 3 frames; `assert_no_alloc` on the sink after one warm-up frame. One plumbing test at
  real-time pace: two runners, a
  `Duplex` world at -12 dB coupling, peers on localhost with filled trust stores, parameters from
  `cv_sim::calib_sim` for the same world, 30 seconds of `Talk::Free`. It must show `partner_mode`
  for at least 95% of frames after the first second, and the gate open in at most 5% of
  bleed-only frames. The pure simulation gives about 0% for this world and about 40% when the
  partner's reports are missing, so 5% tells "wired correctly" from "not wired" and leaves room
  for a busy CI machine. The file runs in under 60 s. Check passes.

### M7-T3 Controller, part 2: mic chain

- **Needs**: M7-T2, M5-T4.
- **Spec**: `05` sections 1.1, 1.4, 2.1 (`chain`, `session`) and 2.3.
- **Files**: `crates/cv-app/src/{app.rs,chain.rs,session.rs}`, `crates/cv-rig/src/lib.rs`,
  `crates/cv-rig/tests/chain.rs`.
- **Do**: mode `process`; `select_output`; `cable_present`; `set_chain` (preset, noise
  suppression, gate, bypass, output volume, stale policy, queue size, Advanced overrides) through
  `params_for`; new parameters whenever the profile, the chain settings, the link state or
  `norm_offset_db` change, published as `chain.effective`; the gate forced open during
  calibration; `chain.partner_mode_active`; every field of `session` from telemetry, the engine
  counters and the queue counters. The rig gains the outputs `a-cable`
  and `b-cable`, named "CABLE Input (VB-Audio Virtual Cable)".
- **Done when**: rig tests at real-time pace: `set_mode process` without an output device stays
  in `monitor` with `CABLE_MISSING`; after each controller chose its own cable with
  `select_output` (by ID: the rig's two cables have the same name) both reach `process`, and
  after a calibration `chain.partner_mode_active` is true on both; cutting the link turns it
  false within 1 s while the gate keeps working on the static threshold; at -12 dB coupling, A
  talking alone for 10 s (through the rig's talk handle) leaves B's cable output silent in at
  least 95% of those frames, and not silent with `bypass` (silent: a rendered frame under
  -75 dBFS; the room noise alone is -68); changing the preset changes
  `chain.effective.c_hi_db`; the output volume follows section 1.4 (null gives the calibrated
  value, a number replaces it); after A's simulated input volume is lowered by 6 dB, A's own
  speech still passes; `session.blocked_partner_s` grows on B while A talks, and
  `session.bypass_used` turns true. The file runs in under 150 s. Check passes.

### M7-T4 Latency test

- **Needs**: M7-T3.
- **Spec**: DSP spec 8; `05` section 1.9.
- **Files**: `crates/cv-core/src/latency.rs`, `crates/cv-app/src/latency.rs`,
  `crates/cv-rig/src/lib.rs`, `crates/cv-rig/tests/latency.rs`.
- **Do**: `cv_core::latency::estimate(mic: &[f32], cable: &[f32]) -> Option<u32>` in milliseconds,
  on 1 ms envelopes; `None` when the microphone signal holds no speech. The latency queue and
  its flag in the runner: while a test runs, the microphone's sink and the second capture stream
  each push the ten 1 ms levels of every frame. The controller part: `run_latency_test` as in
  `05` section 1.9. The rig gains an input `a-cable-out`, named "CABLE Output (VB-Audio Virtual
  Cable)", fed by a `route` from `a-cable` with a 20 ms delay.
- **Done when**: the pure test recovers delays of 40, 72 and 150 ms within 2 ms from synthetic
  envelopes with noise, and returns `None` for silence; the rig test reports 60 ms within 12 ms
  (the 20 ms of the route, the engine's 30 ms, and one tick of 10 ms in the queue); a virtual
  user who stays silent gives `LATENCY_NO_SPEECH`; without the cable device the test ends with
  `LATENCY_NO_CABLE`; `assert_no_alloc` on the sink with the latency flag set. The file runs in
  under 60 s. Check passes.

### M7-T5 `cv-probe run` and `latency`

- **Needs**: M7-T4, M5-T5.
- **Spec**: `07` section 5.3 and protocol H1; `05` sections 6 (`A-DISCORD-CHAIN`) and 7.
- **Files**: `crates/cv-probe/src/{cmd_run.rs,cmd_latency.rs}`, `crates/cv-probe/tests/two_copies.rs`.
- **Do**: `run [--out-device <part of the name or ID>] [--preset strict|balanced|relaxed] [--no-ns] [--trace <minutes>]`
  starts the mic chain, prints the Discord settings text, then one status line twice a second:
  own level, partner level, gate state and reason, smart or plain mode, queue events. Keys: `b`
  bypass, `1` `2` `3` presets, `l` latency test (prints "Say a few words now." and then "The mic
  chain adds about N ms."), `q` quit. On exit it prints the session counters from `session` and
  writes the run report. With `--trace` it records a trace for that many minutes from the start.
  If the output device is missing it prints the VB-CABLE instructions and exits with code 2.
  `latency` is the same test as a command of its own, for when `run` is not running: it starts
  the mic chain, runs the test, prints the line and exits. Two copies of `cv-probe` must not run
  on one PC at the same time; the second one finds the instance lock taken and exits with code 2
  and "Couple Voice is already running on this PC."
- **Done when**: an in-process rig test runs `run --out-device a-cable --trace 1` and the same
  for B with `b-cable`, for 8 seconds, presses `b` twice on both, `l` once on A (A's virtual user
  talks; the rig has a cable capture device for A only) and then `q` on both through the scripted
  terminals, and finds the counters, the preset and "Bypass used: yes" in both run reports, a
  latency within 12 ms of 60 ms in A's, and a trace file from each; `run`
  without the cable device returns 2 and prints the VB-CABLE address; `latency` as its own
  command prints a number within 12 ms of 60 ms. The file runs in under 150 s. Check passes; CI
  uploads the new `cv-probe.exe`.

### M7-T6 Hand over H1 (**STOP**)

- **Needs**: M7-T5, M6-T7; G1 answered with "continue".
- **Spec**: `07`, protocol H1 and gate G2.
- **Files**: `docs/plan/STATUS.md`.
- **Do**: as M5-T6, for H1. The steps include installing VB-CABLE, which only the user does.
- **Meanwhile**: M8-T1 to M8-T9.
- **Done when**: the user has the steps and the link, and `STATUS.md` says what is being waited
  for.

### M7-T7 Take in the H1 results

- **Needs**: the user's report from H1.
- **Spec**: `07`, protocol H1 (pass criteria) and gate G2.
- **Files**: `docs/validation/H1-<date>.md`; `testdata/traces/H1-*.cvtrace`;
  `05-app-and-ui-spec.md` and `crates/cv-core/src/advice.rs` if Discord's setting names differ;
  `09-decisions.md` (answers to Q5, Q6 and Q7).
- **Do**: commit the traces. Write the validation note: each answer of the friend, the latency
  numbers, the counters of the run reports, what the user said about the game and its anti-cheat,
  pass or fail per criterion. Correct the Discord settings text if the user
  saw other names. Fix what failed, or add tasks for it to `STATUS.md`. Present gate G2 with a
  recommendation.
- **Done when**: the note is committed and the user has answered G2.

---

## M8. The app

Goal: the same functions in a window a non-developer can use.

### M8-T1 Controller, part 3: advice actions, settings, persistence

- **Needs**: M7-T3.
- **Spec**: `05` sections 1.4 (stale profile), 1.6, 2.1 (`settings`, `advice`) and 2.3.
- **Files**: `crates/cv-app/src/{app.rs,advice_actions.rs,settings.rs}`, `crates/cv-rig/tests/app.rs`.
- **Do**: `apply_advice` and `undo_advice` (the volume search of section 1.6, the stored previous
  value, the `applied` flag); `set_settings`; `config.json` saved 500 ms after the last change;
  the `stale` flag of a profile. After this task every command of section 2.3 is handled, except
  `export_diagnostics` (M8-T8) and the call check commands (M9-T2), which still answer with
  `NOT_AVAILABLE`.
- **Done when**: rig tests: `apply_advice` for `A-GAIN-LOW` on a quiet simulated microphone
  raises the simulated volume by the advised amount within 0.5 dB, `undo_advice` restores the old
  value exactly, and the gate thresholds follow through `norm_offset_db`; a changed setting is in
  `config.json` after 1 s and survives a restart; a profile whose `created_utc` is 91 days old is
  `stale`; a table test sends every `Command` once, in a state where it applies and in one where
  it does not, and each gives a state change or a notice (`NOT_AVAILABLE` when it does not
  apply). The file runs in under 120 s. Check passes.

### M8-T2 TypeScript bindings

- **Needs**: M8-T1.
- **Spec**: `05` section 2.
- **Files**: `crates/cv-app/src/*.rs` (derives), `app/src/ipc/bindings/*`, `scripts/check.sh`.
- **Do**: derive `TS` on every type that crosses to the interface. Export with the test that
  `ts-rs` generates, into `app/src/ipc/bindings/`. Add to `check.sh`: run the export, then
  `git diff --exit-code app/src/ipc/bindings`. Read the `ts-rs` source for the export mechanism of
  the installed version.
- **Done when**: bindings are committed; changing a Rust field without regenerating fails the
  check. Check passes.

### M8-T3 Tauri shell

- **Needs**: M8-T2, M0-T3.
- **Spec**: `05` section 3.
- **Files**: `app/src-tauri/src/{lib.rs,commands.rs,sink.rs,tray.rs}`, `app/src-tauri/tauri.conf.json`,
  `app/src-tauri/capabilities/default.json`.
- **Do**: start `cv-app` with the Windows backend, a `MonotonicClock` and `Rnnoise`; `cv_command`
  and `cv_get_state`; the `UiSink` that emits the three events; a tray icon with Open and Quit
  (the rest of the menu comes in M9-T3); closing the window as in section 3 (the window is
  destroyed, the process keeps running, the tray builds a new window); single instance;
  `--minimized`. The agent cannot run this. Keep the code small and read the Tauri sources for
  every call used.
- **Done when**: the CI `windows` job builds the installer. "Built, not validated (H2)".

### M8-T4 Front-end foundation

- **Needs**: M8-T2.
- **Spec**: `05` section 4.
- **Files**: `app/src/{ipc,store,components,styles,fixtures}`, `app/src/dev/Gallery.tsx`,
  `app/tests/e2e/gallery.spec.ts`.
- **Do**: the store; `client.ts`; a mock that serves fixtures and animates meters; all components
  with Vitest tests; design tokens. Write all 22 fixtures as JSON that type-checks against the
  bindings (import them in a `.ts` file with `satisfies AppState`). A gallery page, reachable only
  in development builds, shows every component for a given fixture.
- **Done when**: component tests pass; a Playwright test renders the gallery for each fixture
  and saves a screenshot; the agent has looked at the screenshots. Check passes.

### M8-T5 Screens: Setup, Home, Pair

- **Needs**: M8-T4.
- **Spec**: `05` section 5 (Setup, Home, Pair) and section 2.5 (notice texts).
- **Files**: `app/src/screens/{Setup.tsx,Home.tsx,Pair.tsx}`, `app/src/App.tsx`,
  `app/tests/e2e/{setup,home,pair}.spec.ts`.
- **Do**: build the three screens from `AppState` only. Navigation in `App.tsx`: Setup while no
  microphone has been chosen; otherwise Home, with buttons to Pair, Calibrate, Mic chain and
  Settings (M9-T2 adds Call check). The pairing code and incoming requests open on their own when
  the state holds them. A notice appears as a banner with the message of its code.
- **Done when**: Playwright tests for the fixtures `first-run`, `no-partner`, `solo-result`,
  `discovered-untrusted`, `pairing-code`, `connected-uncalibrated`, `reconnecting` and
  `mic-unplugged` assert the key texts of the spec and that each button sends the expected
  command to the mock; screenshots reviewed. Check passes.

### M8-T6 Screens: Calibrate, Results

- **Needs**: M8-T4.
- **Spec**: `05` section 5 (Calibrate, Results) and section 6.
- **Files**: `app/src/screens/{Calibrate.tsx,Results.tsx}`, `app/tests/e2e/{calibrate,results}.spec.ts`.
- **Do**: the checklist page, the step page for talker and listener, the failure page in its
  host and guest forms, the incoming request; Results with the two columns and the advice cards,
  whose buttons act by the action's kind.
- **Done when**: tests for `cal-incoming`, `cal-countdown-i-talk`, `cal-recording-partner-talks`,
  `cal-step-failed`, `results-excellent`, `results-good` and `results-poor`; the countdown ring
  moves with `ms_left`; `cal-step-failed` shows Retry and Cancel, and the same fixture with
  `i_decide` false shows "Waiting for" and no Retry; a `change_volume` button sends
  `apply_advice` and then shows Undo, an `open_mic_chain` button opens the Mic chain screen and
  sends nothing, a `start_calibration` button sends `start_calibration`; the Separation line
  shows `sep_typ`; screenshots reviewed. Check passes.

### M8-T7 Screens: Mic chain, Settings

- **Needs**: M8-T4.
- **Spec**: `05` section 5 (Mic chain, Settings).
- **Files**: `app/src/screens/{MicChain.tsx,Settings.tsx}`, `app/tests/e2e/{chain,settings}.spec.ts`.
- **Do**: every control of the two tables, wired to `set_chain`, `set_settings`, `select_output`,
  `run_latency_test`, `forget_peer`, `start_trace`. The VB-CABLE link opens through the opener
  plugin; in the mock it is a normal link.
- **Done when**: tests for `chain-on-partner-aware`, `chain-on-static-fallback`,
  `chain-cable-missing` and `settings`; every control sends the right `set_chain` or
  `set_settings` patch; Advanced is closed by default; screenshots reviewed. Check passes.

### M8-T8 Diagnostics and traces from the app

- **Needs**: M8-T1, M8-T7.
- **Spec**: `07` section 5.4; `05` sections 1.9 and 5 (Settings).
- **Files**: `crates/cv-app/src/diagnostics.rs`, `crates/cv-rig/tests/diagnostics.rs`,
  `app/src/screens/Settings.tsx`, `app/tests/e2e/settings.spec.ts`.
- **Do**: `export_diagnostics { path }` writes the file of `07` section 5.4. Settings gets
  "Export diagnostics" (the dialog plugin picks the path; the mock sends a fixed path) and
  "Record a trace" for 1, 3 or 5 minutes.
- **Why here**: H2 asks the user for this file.
- **Done when**: a rig test calibrates, runs the mic chain for 5 seconds and exports: the file
  has exactly the top-level keys of the documented shape, the profile and counters in it equal
  the state, and it contains nothing shaped like audio samples (the test walks the JSON and fails
  on any array longer than 2000 numbers) and no private key; a trace started with `start_trace`
  and stopped with `stop_trace` is accepted by `TraceReader` and replays with
  `cv_core::trace::replay`; the screen test clicks both buttons and sees the commands. The rig
  file runs in under 90 s. Check passes.

### M8-T9 Interface review pass

- **Needs**: M8-T5, M8-T6, M8-T7, M8-T8.
- **Spec**: `05` sections 4 (rules) and 5; `07` section 4.
- **Files**: `docs/validation/ui-review-<date>.md`; whatever the review changes under `app/src`.
- **Do**: open every screenshot. Check that nothing is clipped at 420 × 600, that text contrast
  is sufficient, that the keyboard focus order is sensible (a Playwright test tabs through each
  screen), that all texts match `05`, and that no jargon slipped in. Fix what is found.
- **Done when**: the review note lists what was checked and what was changed. Check passes.

### M8-T10 Hand over H2 (**STOP**)

- **Needs**: M8-T3, M8-T9; G2 answered with "go on".
- **Spec**: `07`, protocol H2.
- **Files**: `docs/plan/STATUS.md`.
- **Do**: as M5-T6, for H2, with the `installer` artifact.
- **Meanwhile**: M9-T1 to M9-T3.
- **Done when**: the user has the steps and the link, and `STATUS.md` says what is being waited
  for.

### M8-T11 Take in the H2 results

- **Needs**: the user's report from H2.
- **Spec**: `07`, protocol H2.
- **Files**: `docs/validation/H2-<date>.md`; `09-decisions.md` (answers to Q4 and Q10).
- **Do**: write the note with a yes or no per step and the user's remarks about the interface.
  Fix what failed, or add tasks for it to `STATUS.md`.
- **Done when**: the note is committed and every failed step has a fix or a task.

---

## M9. Call check, monitor, polish

Goal: the remaining functions, and a long session on the real PCs.

### M9-T1 Call check analysis

- **Needs**: M1-T1.
- **Spec**: DSP spec 7.
- **Files**: `crates/cv-core/src/callcheck.rs`.
- **Do**: `analyse(mic_det_db: &[f32], loopback_db: &[f32], noise_n90_det_db: Option<f32>) -> CheckResult`
  with `CheckResult { outcome, echo_level_db, echo_delay_ms }`.
- **Done when**: tests with synthetic envelopes: an echo at -30 dB and 180 ms is found with the
  level within 3 dB and the delay within 10 ms; no echo gives `pass`; unrelated loud sound (noise
  bursts, as game audio would be) gives no false `fail` in 20 seeded runs; a microphone series
  with under 2 seconds of speech gives `no_speech`. Check passes.

### M9-T2 Call check flow

- **Needs**: M9-T1, M8-T1, M8-T5, M7-T1.
- **Spec**: `05` sections 1.8 and 5 (Call check); `04` section 5.4.
- **Files**: `crates/cv-core/src/control.rs` (the five `check_*` messages),
  `crates/cv-app/src/callcheck.rs`, `crates/cv-app/tests/callcheck_flow.rs`,
  `crates/cv-rig/src/lib.rs`, `crates/cv-rig/tests/callcheck.rs`,
  `app/src/screens/CallCheck.tsx`, `app/tests/e2e/callcheck.spec.ts`.
- **Do**: the flow as a state machine without I/O, like the calibration orchestrator, and the
  controller part that opens and closes the loopback stream. The screen, and its button on Home.
  The rig gains "Discord": a `route`
  from each cable output to the loopback of the other PC's headphones, 180 ms late. Its virtual
  users follow `call_check`.
- **Done when**: flow tests on virtual time, without network or audio (two flow machines fed
  with synthetic level series): both rounds in order; a guest who declines gives
  `CHECK_DECLINED`; `no_speech` in a round, then the host's retry repeats that round only, and
  only the host's state has `i_am_host`; a missing result gives `CHECK_TIMEOUT`; a lost link
  ends the check. Rig tests at -18 dB coupling: with B's chain in `bypass`, A's round ends in
  `fail` with an echo level within 3 dB of A's `own.normal.raw.p50` (from its profile) plus the
  coupling, and a delay within 30 ms of 220 ms (the route's 180 ms, the engine's 30 ms and one
  tick in the queue); with B calibrated and its gate on, A's round ends in `pass`; a loopback
  device that was removed gives `CHECK_LOOPBACK_FAILED`. Screen tests for `call-check-incoming`,
  `call-check-pass` and `call-check-fail`; screenshots reviewed. The rig file runs in under
  150 s. Check passes.

### M9-T3 Tray, autostart, window lifetime

- **Needs**: M8-T3.
- **Spec**: `05` section 3.
- **Files**: `app/src-tauri/src/{tray.rs,lib.rs}`, `app/src-tauri/tauri.conf.json`,
  `app/src-tauri/capabilities/default.json`.
- **Do**: the full tray menu (Open, Mode, Bypass, Quit) and the tooltip, both from `AppState`;
  the menu's Mode and Bypass entries send `set_mode` and `set_chain`; the autostart switch
  through the plugin, launching with `--minimized`. Read the code once more to confirm that no
  timer or task keeps a destroyed window alive.
- **Done when**: the CI `windows` job builds the installer. "Built, not validated (H3)".

### M9-T4 Hand over H3 (**STOP**)

- **Needs**: M9-T2, M9-T3; H2 passed.
- **Spec**: `07`, protocol H3.
- **Files**: `docs/plan/STATUS.md`.
- **Do**: as M5-T6, for H3, with the `installer` artifact.
- **Meanwhile**: M10-T1 to M10-T3.
- **Done when**: the user has the steps and the link, and `STATUS.md` says what is being waited
  for.

### M9-T5 Take in the H3 results

- **Needs**: the user's report from H3.
- **Spec**: `07`, protocol H3 (pass criteria); `01` section 5 (NFR-2, NFR-3, NFR-6).
- **Files**: `docs/validation/H3-<date>.md`; `09-decisions.md` (answer to Q7).
- **Do**: write the note: the call check results, the counters from both diagnostics files,
  processor and memory use against their targets, and what the user said about the game and its
  anti-cheat. Fix what failed, or add tasks for it.
- **Done when**: the note is committed and every failed criterion has a fix, a task or a decision.

---

## M10. Release

Goal: version 0.1.0 on GitHub, with documents a non-developer can follow.

### M10-T1 User documentation

- **Needs**: M8-T9.
- **Spec**: `08-release-and-licensing.md` sections 4 and 5.
- **Files**: `README.md`, `SECURITY.md`, `CHANGELOG.md`, `docs/img/*`.
- **Do**: write the README from its outline, with screenshots taken from the Playwright
  fixtures; the privacy statement word for word; `SECURITY.md` from its outline; the changelog
  entry for 0.1.0.
- **Done when**: a person who has never seen the project can install it and reach a calibrated
  mic chain by following the README only. The user confirms this by reading it.

### M10-T2 Licences

- **Needs**: M9-T3.
- **Spec**: `08` sections 1 to 3.
- **Files**: `THIRD_PARTY_NOTICES.md`, `about.toml`, `about.hbs`, `scripts/notices.sh`,
  `scripts/check.sh`, `app/src-tauri/tauri.conf.json` (the file as an installer resource).
- **Do**: generate the notices from the lock files with `cargo about` and `pnpm licenses`. Add a
  step to `check.sh` that regenerates them and fails when the committed file differs. Link the
  file from the Settings screen.
- **Done when**: the notices file is generated, not written by hand; adding a scratch dependency
  with a licence outside the allow list makes `check.sh` fail (try it once, do not commit it); CI
  is green.

### M10-T3 Release workflow

- **Needs**: M0-T4.
- **Spec**: `08` section 7; `01` section 5 (NFR-9).
- **Files**: `.github/workflows/release.yml`, `scripts/check.sh`.
- **Do**: on a tag `v*`: build on Windows, fail if the installer is larger than 15 MB, and attach
  the installer, `cv-probe.exe` and `SHA256SUMS.txt` to a draft GitHub release. The user
  publishes the draft. Add a step to `check.sh` that fails when the version in
  `[workspace.package]` differs from the one in `tauri.conf.json`.
- **Done when**: a tag `v0.1.0-rc.1` produces a draft release with the three files. A tag and a
  draft release are visible on GitHub, so ask the user before pushing the tag.

### M10-T4 Signing decision (gate G3)

- **Needs**: M10-T3.
- **Spec**: `08` section 6; `07`, gate G3.
- **Files**: `docs/validation/G3-<date>.md`, `09-decisions.md`; `.github/workflows/release.yml`
  and `README.md` if signing is chosen.
- **Do**: check the current terms of each option on the day. Present them to the user. Implement
  the choice.
- **Done when**: the user's choice is recorded as a decision and the release workflow matches it.

### M10-T5 Release

- **Needs**: every task above; H0b, H1, H2 and H3 repeated by the user on the release candidate.
- **Spec**: `08` section 8 (checklist); `01` section 7.
- **Files**: `CHANGELOG.md`, `docs/plan/STATUS.md`.
- **Do**: go through the release checklist with the user. The user approves the tag and publishes
  the draft release.
- **Done when**: the "done" list in `01-product-spec.md` section 7 is true and `v0.1.0` is tagged.

---

## M11. Optional and research

Not scheduled. Each needs its own short plan and a decisions entry before work starts.

| Item | Note |
|---|---|
| DeepFilterNet as a second noise suppressor | Dual MIT or Apache-2.0, code and weights. Not maintained since 2024. Needs a DSP thread because it is too slow for the capture callback. The detector stays on RNNoise |
| Per-process loopback for the call check | `wasapi` crate 0.28 has `new_application_loopback_client(process_id, include_tree)`. Removes the "pause game sound" step |
| Cancellation while both talk | Send the partner's audio over the LAN as a reference and run `aec3`. This breaks principle 3 (no audio leaves the PC) and needs an explicit decision by the user |
| Ignore partner levels that the user's own voice explains | With strong bleed, the partner's reports also contain the user's own voice, so the short hold applies to the user's own speech too. Tried in the planning simulation (appendix B). The gain is small and only shows when the bleed is very strong (coupling of about -8 dB or stronger) |
| Automatic updates | `tauri-plugin-updater` with GitHub releases |
| Opening the gate slightly before speech | Use spare delay to start the attack one frame early |
| Voice-probability assist | Require RNNoise's voice probability above a limit to open, to reject keyboard noise |
| Windows 10 support statement | Test on Windows 10 22H2 |
| Own virtual audio device | Needs a signed kernel driver. Out of reach for a hobby project |
