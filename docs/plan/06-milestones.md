# 06. Milestones and tasks

How to read a task:

- **Needs**: tasks that must be done first.
- **Spec**: where the behaviour is defined. Read it before coding. Do not restate it in code
  comments; link to it.
- **Files**: what to create or change. Paths are from the repository root.
- **Do**: the steps.
- **Done when**: checks that must all pass. "Check passes" means `./scripts/check.sh` exits 0.
  Every task also needs the CI run for its last commit to be green on both jobs.

One task is sized for one agent session. Finish it completely, update `STATUS.md`, commit, push.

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

Safe to run in parallel, because they touch different crates: M2, M3 and M4 after M1; M6 alongside
M4 and M5; front-end tasks M8-T4 to M8-T7 alongside M9 back-end tasks. Two agents must never work
in the same crate at the same time.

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
  5. `deny.toml`: allow MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC, Zlib, Unicode-3.0,
     MPL-2.0, CC0-1.0, OpenSSL; deny everything else. Add exceptions only with a decisions entry.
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
- **Spec**: `03-dsp-spec.md` sections 1, 2.3, 2.5.
- **Files**: `crates/cv-core/src/{lib.rs,consts.rs,level.rs,stats.rs}`.
- **Do**: `consts` with every named constant of the DSP spec. `level::rms_db(&[f32])`,
  `level::peak_db`, `level::db_to_cdb`, `cdb_to_db` with clamping. `stats::percentile(&mut [f32], q)`
  (linear interpolation, sorts in place), `stats::running_max(&[f32], n) -> Vec<f32>`.
- **Done when**: tests cover the level vectors of spec section 10; percentile matches
  `[1,2,3,4] → p50 = 2.5, p25 = 1.75`; empty input returns `NaN` and is documented; a `proptest`
  shows `rms_db` rises by 6.02 ± 0.01 dB when the signal is doubled. Check passes.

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
  after 2 seconds; output never contains `NaN`; `reset` makes two runs identical. Check passes.

### M1-T4 Front end of the engine

- **Needs**: M1-T2, M1-T3.
- **Spec**: DSP spec 2.3, 2.4, 4.4 steps 2 to 5 and 10.
- **Files**: `crates/cv-core/src/frontend.rs`, `crates/cv-core/src/util.rs`.
- **Do**: `FrontEnd::new(ns: Box<dyn NoiseSuppressor>)`;
  `process(&mut self, input: &Frame, norm_offset_db: f32) -> FrontOut` where `FrontOut` holds
  `hp_delayed: Frame`, `ns: Frame`, `levels: FrameLevels` and the `LevelReport` for the frame.
  `util::id_hash(&str) -> String` (FNV-1a 32-bit, 8 hex characters).
- **Done when**: tests show `prev_max_det_cdb` is the maximum of the previous 4 frames; `seq`
  increments by one; `norm_offset_db = 6` lowers both reported levels by 6.00 dB; the clipped flag
  is set for a frame containing ±1.0; a test with `assert_no_alloc` proves `process` does not
  allocate. Check passes.

### M1-T5 Level report encoding

- **Needs**: M1-T1.
- **Spec**: DSP spec 4.6.
- **Files**: `crates/cv-core/src/report.rs`.
- **Do**: `LevelReport` struct, `encode(&self) -> [u8; 18]`, `decode(&[u8]) -> Option<LevelReport>`.
- **Done when**: the hex test vector of spec section 10 passes both ways; `proptest` round trip;
  `decode` returns `None` for wrong kind, short input, empty input; extra trailing bytes are
  ignored. Check passes.

### M1-T6 Trace files

- **Needs**: M1-T5.
- **Spec**: DSP spec 9.
- **Files**: `crates/cv-core/src/trace.rs`.
- **Do**: `TraceHeader`, `TraceFrame`, `TraceWriter<W: Write>`, `TraceReader<R: BufRead>`.
  The writer buffers; it is used from a non-real-time thread only.
- **Done when**: round-trip test of 1000 frames with reports and a marker; reader rejects a file
  whose first line is not a `cvtrace` header with version 1; unknown header fields are ignored.
  Check passes.

### M1-T7 Basic signal generators

- **Needs**: M1-T1.
- **Files**: `crates/cv-sim/src/{lib.rs,gen.rs,rng.rs}`.
- **Do**: `rng::Xorshift64` (seeded, no external crate). `gen::sine(freq, amp, n)`,
  `gen::white(amp, n, seed)`, `gen::silence(n)`, `gen::frames(&[f32]) -> impl Iterator<Item = Frame>`.
- **Done when**: same seed gives identical output; white noise RMS is within 0.2 dB of the
  requested value over 1 second. Check passes.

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

### M2-T2 File backend

- **Needs**: M2-T1.
- **Files**: `crates/cv-audio/src/file_backend.rs`.
- **Do**: `FileBackend::new(inputs: Vec<(String, PathBuf)>, render_dir: PathBuf, pace: Pace)`
  with `Pace::RealTime` or `Pace::Fast`. Each input WAV is a capture device. `open_render` writes
  a mono 48 kHz WAV named after the device ID. `volume` returns a fixed value and
  `set_volume_scalar` stores it in memory. A capture stream runs on its own thread and calls
  `on_frame` with a simulated clock (`frame index × 10 000 µs`) in `Fast` pace.
- **Done when**: a test plays a generated 3-second WAV and receives 300 frames whose samples
  match; a render test writes what it was given. Check passes.

### M2-T3 Windows backend: devices and capture

- **Needs**: M2-T1.
- **Spec**: architecture section 8; appendix A3 and "API differences".
- **Files**: `crates/cv-audio/src/windows/{mod.rs,cpal_backend.rs}`, `crates/cv-audio/Cargo.toml`.
- **Do**:
  1. Everything under `#[cfg(windows)]`. `cpal`, `windows`, `windows-core` as
     `[target.'cfg(windows)'.dependencies]`.
  2. `CpalBackend::devices`: inputs and outputs with ID string, name, default flag, default
     format.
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

- **Needs**: M1-T4, M2-T2, M2-T3, M2-T4.
- **Spec**: `07-testing-and-validation.md` section 5 (report format); `05` section 7.
- **Files**: `crates/cv-probe/src/{main.rs,cmd_devices.rs,cmd_solo.rs,cmd_record.rs,report.rs,term.rs}`.
- **Do**:
  1. Global options: `--backend windows|file:<wav>[,<wav>…]` (default `windows` on Windows),
     `--mic <substring of the name or ID>`, `--data-dir <path>`, `--out <folder>` (default the
     current folder).
  2. `devices`: table of inputs and outputs with index, name, format, input volume in dB and
     percent, and whether "CABLE Input" is present.
  3. `solo`: "Stay quiet" for 5 s, then "Talk normally" for 10 s, with a countdown and a live
     one-line meter. Runs `FrontEnd` on every frame. Prints and saves the solo report.
  4. `record --seconds N --wav <path>`: writes the raw microphone to a WAV. Prints a warning that
     the file contains audio and stays on this PC. Not used in any H check.
  5. Exit code 0 on success, 2 on user-fixable problems (no microphone, too quiet), 1 otherwise.
- **Done when**: an integration test runs `solo` with `--backend file:` on a generated WAV (5 s
  noise at -70 dBFS, then 10 s voiced signal at -26 dBFS) and the saved report has noise n90 within
  2 dB of -70 and own p50 within 3 dB of -26; check passes; CI uploads `cv-probe.exe`.

### M2-T6 Hand over H0a (**STOP**)

- **Needs**: M2-T5, M0-T4.
- **Spec**: `07-testing-and-validation.md`, protocol H0a.
- **Do**: confirm the latest CI run on the branch is green and has the `cv-probe` and `installer`
  artifacts. Give the user the H0a steps with the link to the run page. Set `STATUS.md` to
  "waiting for user: H0a".
- **Meanwhile**: M3, M4.
- **Done when**: the user's result is filed as `docs/validation/H0a-<date>.md` and any failure has
  a follow-up task in `STATUS.md`.

---

## M3. Analysis, advice, simulation model

Goal: everything the Advisor computes, proven on synthetic rooms.

### M3-T1 Partner envelope

- **Needs**: M1-T5.
- **Spec**: DSP spec 4.1.
- **Files**: `crates/cv-core/src/envelope.rs`.
- **Do**: `PartnerEnvelope::new(h_ms, release_db_s, stale_ms)`, `push_report`, `value(now) -> EnvOut { e_db, clip_bonus_db, link_ok }`,
  `set_times(...)`. Fixed-capacity storage, no allocation after `new`.
- **Done when**: the two envelope vectors of spec section 10 pass; reordered reports give the same
  maximum; a full window replaces its lowest entry; `link_ok` turns false 100 ms after the last
  report and true on the next; `assert_no_alloc` test. Check passes.

### M3-T2 Step statistics

- **Needs**: M3-T1, M1-T1.
- **Spec**: DSP spec 3.2, 3.3, 3.4.
- **Files**: `crates/cv-core/src/calib/{mod.rs,steps.rs}`.
- **Do**: `StepSeries { l_raw, l_det, peak_db, vad, e }` (vectors, one entry per frame).
  `analyse_silence(&StepSeries) -> Result<NoiseStats, StepIssues>`,
  `analyse_talker(&StepSeries, &NoiseStats, loud: bool)`,
  `analyse_listener(normal: &StepSeries, loud: &StepSeries, &NoiseStats)`. Each returns its
  statistics plus `errors` and `warnings` as codes. Trimming of 300 ms happens here.
- **Done when**: table-driven tests build level series by hand and hit every check in the three
  spec tables, both passing and failing; the "not measurable" branch is covered. Check passes.

### M3-T3 Lag, derived values, verdict, profile

- **Needs**: M3-T2.
- **Spec**: DSP spec 3.5 to 3.8; `05` section 1.4.
- **Files**: `crates/cv-core/src/calib/{lag.rs,derive.rs,profile.rs}`.
- **Do**: `estimate_lag(l_det, reports_by_frame) -> i32`; `derive(noise, own, bleed, coupling, lag) -> Derived`;
  `Verdict`; `Profile` and `ProfileHalf` with serde, `schema`, file-name helper
  `profile_file_name(my_mic_hash, peer_id, peer_mic_hash)`.
- **Done when**: lag test recovers shifts of -2 to +6 frames on a synthetic envelope; `derive`
  tests cover: separable, not separable (`lo > hi`), noise-limited; verdict boundaries at exactly
  18, 8 and -3; the JSON example in the spec deserialises; a profile with `schema: 2` is rejected
  with a clear error. Check passes.

### M3-T4 Advice rules and text

- **Needs**: M3-T3.
- **Spec**: DSP spec 6; `05` section 6.
- **Files**: `crates/cv-core/src/advice.rs`.
- **Do**: `advise(&ProfileHalf, &AdviceContext) -> Vec<Advice>` and `render(&Advice) -> AdviceText`.
- **Done when**: one test per rule for the condition being met and not met; order test; text test
  checks that every `{value}` placeholder is filled and that no rendered text contains `{` or
  `NaN`; `A-GAIN-LOW` is absent when `raise_db < 2`. Check passes.

### M3-T5 Simulation model

- **Needs**: M1-T7.
- **Spec**: `appendix-b-simulation.md`; `reference/gate_sim.py` is the model to port.
- **Files**: `crates/cv-sim/src/{speech.rs,room.rs,net.rs,clock.rs}`.
- **Do**:
  1. `speech::SpeechGen`: port of `speech()` in the reference script, at 48 kHz, seeded, with the
     same parameters (utterance length, syllable length, level spread, unvoiced share, talk
     fraction). Returns samples and per-frame activity.
  2. `room::Room::new(coupling_db, rt60_s, drr_db, delay_ms, seed)`: a sparse impulse response:
     one direct tap, plus 64 taps at random delays between 2 and 500 ms after it with gains
     `N(0,1) · exp(-6.908 · t / rt60)`, the tail scaled for the requested direct-to-reverberant
     ratio, the whole response scaled so its energy equals `10^(coupling_db/10)`.
     `Room::apply(&[f32]) -> Vec<f32>`.
  3. `net::NetModel { base_ms, jitter_ms, loss, seed }`: for each report gives an arrival time or
     drops it. Jitter is exponential.
  4. `clock::Skew { ppm }` for the output queue tests.
- **Done when**: speech generator's long-term level is within 1 dB of the request and its
  per-frame level distribution has a p50 to p10 spread between 8 and 20 dB; room energy test
  (white noise in, level out equals coupling ± 0.5 dB); net model statistics test. Check passes.

### M3-T6 Simulated calibration end to end

- **Needs**: M3-T3, M3-T5, M1-T4.
- **Files**: `crates/cv-sim/src/calib_sim.rs`, `crates/cv-sim/tests/calibration.rs`.
- **Do**: build two virtual PCs. For each calibration step generate both microphones' signals
  (own speech or silence, plus the other's speech through the room, plus noise at -68 dBFS), run
  each through `FrontEnd` (with `DelayOnly`), exchange reports through `NetModel`, feed
  `PartnerEnvelope`, collect `StepSeries`, and run the analysis into a `Profile`.
- **Done when**: for coupling -25, -18, -12 and -8 dB with the default net model:
  `c_p98` is within 3 dB of the configured coupling; `sep_worst` falls as coupling rises; verdicts
  are `good`, `workable` or better, `workable`, `workable` or `poor` respectively (record the
  actual numbers in the test as comments); estimated lag is 1 frame ± 1; with the net model set to
  60 ms base delay the lag estimate is at least 5 frames and `A-LINK-SLOW` is produced. Check passes.

---

## M4. Networking

Goal: two copies find, trust and talk to each other. All of it is tested on Linux over localhost.

### M4-T1 Identity and trust store

- **Needs**: M0-T1.
- **Spec**: `04-network-protocol.md` section 2; architecture section 9.
- **Files**: `crates/cv-net/src/{lib.rs,identity.rs,trust.rs,error.rs}`.
- **Do**: `Identity` as in the contract. `TrustStore::load(path)`, `is_trusted(&fingerprint)`,
  `add`, `remove`, `list`, atomic save.
- **Done when**: creating twice gives different fingerprints; load after create gives the same
  one; a corrupt file gives an error, never a silent new identity; trust store round trip. Check
  passes.

### M4-T2 Control message types

- **Needs**: M1-T5.
- **Spec**: `04` section 5.
- **Files**: `crates/cv-core/src/control.rs`.
- **Do**: `ControlMsg` enum with serde, tag `t`, snake_case. `to_line()` and `from_line()`.
- **Done when**: every message round-trips; a line with an unknown `t` gives `Ok(None)`; unknown
  fields are ignored; a line over 64 kB is an error. Check passes.

### M4-T3 Node and link

- **Needs**: M4-T1, M4-T2.
- **Spec**: `04` section 4, 5 (framing), 6; appendix A2.
- **Files**: `crates/cv-net/src/{node.rs,link.rs,tls.rs}`.
- **Do**: as in the contract. `tls.rs` holds the certificate verifier from appendix A2 and the one
  `#[allow(deprecated)]` for the `ring` provider, with a comment. The control stream is read by a
  task into a channel so `recv_control` never loses a line.
- **Done when**: tests with two nodes on `127.0.0.1`: fingerprints seen on each side equal the
  other's identity; 100 control messages arrive in order; 500 reports sent at 10 ms intervals
  arrive with at least 99% delivery; `closed()` resolves on both sides after `close`; idle timeout
  fires within 7 s when one node is dropped without closing. Check passes.

### M4-T4 Pairing

- **Needs**: M4-T3.
- **Spec**: `04` section 5.2.
- **Files**: `crates/cv-net/src/pairing.rs`.
- **Do**: pure functions `commit(nI, fpI, fpR)`, `code(fpI, fpR, nI, nR)`; async
  `pair_initiator(&Link)` and `pair_responder(&Link)` returning the code and a handle to send and
  await `pair_confirm`.
- **Done when**: the test vector passes; two honest sides get the same code; a responder that
  receives a reveal not matching the commit fails; `accept: false` from either side fails both;
  the 120 s timeout is covered with paused tokio time. Check passes.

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
- **Spec**: `04` sections 4 (who dials, reconnection), 5.1, 7, 8.
- **Files**: `crates/cv-net/src/peer.rs`.
- **Do**: one async task that owns the `Node`, the `TrustStore` and at most one active `Link`.
  Commands: `Connect(target)`, `Disconnect`, `PairAnswer(bool)`, `Forget(id)`, `Send(ControlMsg)`,
  `SetHello(HelloInfo)`. Events: `Discovered(list)`, `Connecting`, `PairingCode { peer_name, code }`,
  `PairingProgress { i, they }`, `Connected { partner }`, `Control(ControlMsg)`,
  `Disconnected { reason, will_retry }`. It exposes `report_sender()` (a cloneable handle whose
  `send` never blocks) and `set_report_sink(rtrb::Producer<(Micros, LevelReport)>)`.
  Implements: hello exchange and version check; message gating before trust; ping and pong;
  reconnection rule and back-off; duplicate-link rule; the pairing rate limit.
- **Done when**: two managers on localhost: first contact produces the same code on both, and
  after both accept, `Connected`; a restart of one reconnects without pairing; `Forget` then
  reconnect asks for pairing again; killing one side gives `Disconnected` with `will_retry` on the
  dialling side and a reconnect when it returns; reports flow only after trust. All with paused or
  short timers so the test file runs in under 20 s. Check passes.

---

## M5. Two-PC measurement

Goal: the user measures the real room with `cv-probe`. This decides the default constants.

### M5-T1 Config, data folder, profile store, parameters

- **Needs**: M3-T3.
- **Spec**: architecture section 9; `05` section 1.4.
- **Files**: `crates/cv-app/src/{lib.rs,config.rs,store.rs,params.rs,error.rs}`.
- **Do**: `Config` with `schema`, load with defaults, atomic save, corrupt file → reset with a
  notice code. `ProfileStore::load(my_mic, peer, peer_mic)`, `save`, `list`. `params_for` as
  specified. `EngineParams` is defined in `cv-core` in M6-T3; until then define it in
  `cv-core/src/params.rs` now, with all fields and defaults from DSP spec 4.5.
- **Done when**: tests for defaults, round trip, corrupt file, preset mapping (each preset picks
  the right percentile), override precedence, stale policy choosing `t_block`. Check passes.

### M5-T2 Monitor runner

- **Needs**: M5-T1, M2-T1, M3-T1, M4-T6.
- **Spec**: architecture sections 6 and 7.
- **Files**: `crates/cv-app/src/runner.rs`.
- **Do**: `Runner::start(audio, input_id, queues) -> RunnerHandle`. The capture sink owns a
  `FrontEnd` and a `PartnerEnvelope`; per frame it drains partner reports, computes `E`, pushes
  its own report and a `Telemetry` (gate fields empty for now), and unparks the sender thread.
  The sender thread forwards reports to the peer manager's `report_sender`. Queues as in the
  architecture table. `RunnerHandle::stop`.
- **Done when**: a test with `FileBackend` (fast pace) and a loopback pair of peer managers shows
  reports from runner A arriving in runner B's telemetry as `e_db` within 0.1 dB of A's level;
  `assert_no_alloc` on the sink's `on_frame`. Check passes.

### M5-T3 Calibration orchestrator

- **Needs**: M5-T2, M3-T4.
- **Spec**: `04` section 5.3; `05` section 1.5; DSP spec 3.
- **Files**: `crates/cv-app/src/calibration.rs`.
- **Do**: a state machine driven by control messages, a tick, and telemetry. Host and guest
  roles. Emits `CalibrationState` changes. Collects `StepSeries`, runs the analysis, exchanges
  results, builds and saves the profile, computes advice.
- **Done when**: an in-process test runs two orchestrators over real localhost links with
  `SimBackend` audio from `cv-sim` (coupling -18 dB) through all five steps and both end with the
  same profile (each side's `me` equals the other's `partner`); tests for: guest declines, step
  fails then retry succeeds, link drops mid-step (`aborted`), `CAL_TIMEOUT`. The whole file runs
  in under 30 s using fast pace. Check passes.

### M5-T4 `cv-probe pair`, `calibrate`, `status`, `trace`

- **Needs**: M5-T3.
- **Spec**: `07` section 5; `05` sections 5 (Calibrate texts) and 7.
- **Files**: `crates/cv-probe/src/{cmd_pair.rs,cmd_calibrate.rs,cmd_status.rs,cmd_trace.rs}`.
- **Do**:
  1. `pair [--connect <host[:port]>]`: shows found copies, connects (auto when exactly one is
     found), shows the code, asks "Do both PCs show this number? [y/n]".
  2. `calibrate`: needs a trusted partner running `cv-probe calibrate` or the app. Shows the
     checklist, waits for Enter on the host, runs the steps with large text prompts, a countdown
     and a live meter. Prints results and advice for this PC. Writes the report and a trace of
     the whole session.
  3. `status`: link state, round-trip time, both microphones' live levels, for 10 seconds.
  4. `trace --minutes N`: records a trace while both talk normally.
  5. Test-only flags, hidden from help: `--yes` (answer yes to prompts), `--backend sim:<spec>`.
- **Done when**: a process-level test starts two `cv-probe` processes with separate `--data-dir`,
  `--yes` and simulated audio, runs `pair` then `calibrate`, and checks both report files contain
  the same separation numbers mirrored; check passes; CI uploads the new `cv-probe.exe`.

### M5-T5 Hand over H0b (**STOP**)

- **Needs**: M5-T4; H0a passed.
- **Spec**: `07`, protocol H0b and gate G1.
- **Do**: as M2-T6, for H0b. Ask the user to return both report files and both trace files.
- **Meanwhile**: M6.

### M5-T6 Take in the H0b results

- **Needs**: the user's files.
- **Files**: `testdata/traces/H0b-*.cvtrace`, `docs/validation/H0b-<date>.md`,
  `docs/plan/appendix-b-simulation.md`, possibly `03-dsp-spec.md` and `09-decisions.md`.
- **Do**:
  1. Check the traces contain no audio (they cannot, by format) and commit them.
  2. Write the validation note: per microphone pair, the measured noise, own level, bleed,
     coupling percentiles, separation, lag.
  3. Compare with the simulation's assumptions: is the spread between `c_p50` and `c_p98` close to
     the simulated 5 dB? Is own-speech level spread similar? Add a short "real versus simulated"
     table to appendix B.
  4. Present gate G1 to the user with a recommendation.
- **Done when**: the note is committed and the user has answered G1.

---

## M6. Engine core

Goal: the gate, proven in simulation and on recorded traces. No Windows code.

### M6-T1 Gate logic

- **Needs**: M3-T1.
- **Spec**: DSP spec 4.2.
- **Files**: `crates/cv-core/src/gate.rs`.
- **Do**: `GateLogic::new()`, `step(&mut self, l_db, env: &EnvOut, p: &EngineParams) -> GateStep { open, reason, partner_active, t_open_db }`.
  A direct translation of the pseudo-code. No floating-point state other than what the
  pseudo-code has.
- **Done when**: the four gate vectors of spec section 10 pass; a test replays the level arrays
  of one scenario exported from `reference/gate_sim.py` (commit the arrays as a small JSON under
  `crates/cv-core/tests/data/`) and matches the script's open/closed sequence exactly. Check passes.

### M6-T2 Gain stage and limiter

- **Needs**: M1-T1.
- **Spec**: DSP spec 4.3.
- **Files**: `crates/cv-core/src/gain.rs`.
- **Done when**: tests: attack reaches 1.0 in exactly `attack_ms`; release reaches the floor in
  `release_ms`, and in `release_partner_ms` when flagged; `range_db = -80` gives exact zeros;
  `range_db = -24` gives a floor of 0.0631 ± 0.0005; limiter keeps a +6 dB overshoot at or under
  0.891 and recovers; the `silent` flag is right for zeros, for -75 dBFS noise and for -60 dBFS
  noise. Check passes.

### M6-T3 Engine

- **Needs**: M6-T1, M6-T2, M1-T4.
- **Spec**: DSP spec 4.4, 4.5, 4.7; architecture contract.
- **Files**: `crates/cv-core/src/{engine.rs,params.rs,telemetry.rs}`.
- **Do**: as specified, including bypass, the delay line for `w_ms` 10 to 60, parameter changes
  taking effect at a frame boundary without clicks (a change of `w_ms` refills the delay line with
  a 10 ms fade), counters, and `late_raises`.
- **Done when**: tests: total delay equals `480 + w_ms·48` samples (impulse through bypass and
  through an open gate); identical inputs give bit-identical outputs across two runs; changing
  `w_ms` during a tone produces no sample-to-sample jump above 0.1; `assert_no_alloc` over 1000
  frames including `push_report` and `set_params`; a micro-benchmark prints the per-frame cost.
  Check passes.

### M6-T4 Output queue

- **Needs**: M1-T1.
- **Spec**: DSP spec 5.
- **Files**: `crates/cv-core/src/outq.rs`.
- **Do**: `OutputQueue::new(target_frames) -> (OutProducer, OutConsumer)` on `rtrb`.
  `OutProducer::push(&OutFrame)`, `OutConsumer::fill(&mut [f32])`, `OutConsumer::counters()`.
- **Done when**: tests drive producer and consumer with simulated clocks: equal rates for 10
  minutes give zero events; render 100 ppm slow with the gate closed half the time gives silent
  drops only; render 100 ppm fast gives silent inserts only; a continuous tone for 10 minutes at
  300 ppm gives a small number of splices and no underruns, and the spliced output has no
  sample-to-sample jump above 0.2; a stalled producer gives one underrun and recovers; random
  callback sizes from 64 to 2048 samples keep all invariants (`proptest`). Check passes.

### M6-T5 Trace replay

- **Needs**: M6-T1, M1-T6.
- **Spec**: DSP spec 9.
- **Files**: `crates/cv-core/src/trace.rs` (extend), `crates/cv-probe/src/cmd_replay.rs`.
- **Do**: `replay(reader, &EngineParams) -> ReplayResult` with the engine's counters and a
  per-frame gate sequence. `cv-probe replay <file> [--preset strict|balanced|relaxed] [--set key=value]…`
  prints the counters and, when the trace has calibration markers, the fraction of frames open in
  each step.
- **Done when**: a trace written from a simulated session replays to exactly the gate sequence
  the live engine produced; with real traces in `testdata/traces/`, a test replays each and
  asserts: during a step where only the partner talks, the gate is open for less than 2% of
  frames with the Strict preset. If no real traces exist yet the test is skipped with a message.
  Check passes.

### M6-T6 Simulation acceptance

- **Needs**: M6-T3, M3-T6.
- **Spec**: `07` section 3 (scenario table and thresholds); appendix B.
- **Files**: `crates/cv-sim/src/{scenario.rs,metrics.rs}`, `crates/cv-sim/tests/gate_acceptance.rs`.
- **Do**: port `make_world` and `evaluate` of the reference script onto the real `Engine`:
  calibrate in simulation, then run 180 simulated seconds of conversation through two engines and
  compute the metrics. One test per scenario row.
- **Done when**: every scenario meets its thresholds on seeds 0, 1 and 2; the test prints a table
  in the format of appendix B; the full file runs in under 60 s in release mode
  (`cargo test -p cv-sim --release`; add that to `check.sh`). If a threshold cannot be met, stop
  and follow the rule in `AGENTS.md` on thresholds. Check passes.

### M6-T7 Tuning on real traces

- **Needs**: M6-T5, M5-T6.
- **Do**: replay the H0b traces under the three presets and a sweep of `h_ms` (80, 120, 150, 250)
  and `hold_partner_ms` (0, 40, 80). Report leak and own-speech figures per trace. Propose
  defaults. Change defaults only with a decisions entry that shows the numbers.
- **Done when**: `docs/validation/tuning-<date>.md` is committed; defaults confirmed or changed.

---

## M7. Mic chain without the interface

Goal: prove in a real Discord call that the gate removes the echo.

### M7-T1 Render and loopback on Windows

- **Needs**: M2-T3, M6-T4.
- **Spec**: architecture section 8; appendix A3.
- **Files**: `crates/cv-audio/src/windows/cpal_backend.rs`, `crates/cv-audio/src/file_backend.rs`,
  `crates/cv-audio/src/sim_backend.rs`.
- **Do**: `open_render`: 48 kHz, 2 channels, `f32`; the callback calls `RenderSource::fill` into a
  preallocated mono buffer (largest callback: 4800 frames; larger requests are served in pieces)
  and copies to both channels. `open_loopback`: an input stream on an output device, same path as
  capture. `SimBackend`: capture and render driven by explicit clocks with a ppm offset, for
  tests.
- **Done when**: Windows type-check passes; `SimBackend` test passes a tone from a capture device
  to a render device through an `OutputQueue` with 200 ppm offset for 5 simulated minutes without
  underruns. Check passes. "Built, not validated (H1)".

### M7-T2 Full runner

- **Needs**: M7-T1, M6-T3, M5-T2.
- **Spec**: architecture sections 6, 7; `05` sections 1.1, 1.3.
- **Files**: `crates/cv-app/src/runner.rs`.
- **Do**: replace the monitor internals with `Engine`. Add Process mode: open render with an
  `OutConsumer`; the sink pushes `OutFrame`s. Mode changes without restarting capture. Parameter
  updates through the params queue. Supervision and retry as specified. Trace recording: a
  non-real-time task writes telemetry and received reports to a `TraceWriter`.
- **Done when**: tests with `SimBackend`: mode `monitor → process → monitor` keeps frame counters
  continuous; a capture error triggers a restart within 1 s; two runners linked over localhost
  with simulated rooms reproduce the M6-T6 "mid" scenario thresholds end to end through the real
  queues and network code; `assert_no_alloc` on the sink. Check passes.

### M7-T3 Latency test

- **Needs**: M7-T2.
- **Spec**: DSP spec 8.
- **Files**: `crates/cv-core/src/latency.rs`, `crates/cv-app/src/latency.rs`.
- **Done when**: pure test recovers delays of 40, 72 and 150 ms to within 2 ms from synthetic
  envelopes with noise; the app-level test with `SimBackend` (render looped back to a second
  capture device with a configured delay) reports that delay plus the engine's algorithmic delay
  within 12 ms. Check passes.

### M7-T4 `cv-probe run` and `latency`

- **Needs**: M7-T2, M7-T3.
- **Files**: `crates/cv-probe/src/{cmd_run.rs,cmd_latency.rs}`.
- **Do**: `run [--out-device <substring>] [--preset …] [--no-ns] [--trace <minutes>]`: starts the
  mic chain and prints one status line twice a second: own level, partner level, gate state and
  reason, mode (smart or plain), queue events. Keys: `b` bypass, `1` `2` `3` presets, `q` quit.
  On exit prints session counters and writes a report. If the output device is missing, print the
  VB-CABLE instructions and exit with code 2. `latency`: runs the latency test and prints the
  result.
- **Done when**: a process-level test with simulated audio runs `run` for 5 seconds with `--yes`
  and finds the counters in the report; check passes; CI artifact updated.

### M7-T5 Hand over H1 (**STOP**)

- **Needs**: M7-T4; G1 answered.
- **Spec**: `07`, protocol H1 and gate G2.
- **Meanwhile**: M8-T1 to M8-T8.

### M7-T6 Take in the H1 results

- **Needs**: the user's report.
- **Do**: file `docs/validation/H1-<date>.md`. Fix what failed. Correct the Discord settings text
  in `05` and in `advice.rs` if the user found different names. Present gate G2.

---

## M8. The app

Goal: the same functions in a window a non-developer can use.

### M8-T1 Controller

- **Needs**: M7-T2, M5-T3.
- **Spec**: `05` sections 1 and 2.
- **Files**: `crates/cv-app/src/{app.rs,state.rs,command.rs,session.rs,devices.rs}`.
- **Do**: the controller task, `AppState`, `Command`, `Meters`, `Notice`, `UiSink`, timers, device
  poll, volume poll and `norm_offset_db`, advice actions with undo, session statistics, config
  persistence with a 500 ms debounce.
- **Done when**: headless tests with `SimBackend` and a recording `UiSink`: first run → choose
  microphone → `monitor`; two controllers pair, calibrate and both reach `profile` with a verdict;
  `set_mode process` without an output device stays in `monitor` with `CABLE_MISSING`; unplugging
  the simulated microphone gives `AUDIO_DEVICE_GONE` and recovery; `apply_advice` changes the
  simulated volume and `undo_advice` restores it, and the gate thresholds follow through
  `norm_offset_db`; state emissions never exceed 10 per second. Check passes.

### M8-T2 TypeScript bindings

- **Needs**: M8-T1.
- **Spec**: `05` section 2.
- **Files**: `crates/cv-app/src/*.rs` (derives), `app/src/ipc/bindings/*`, `scripts/check.sh`.
- **Do**: derive `TS` on every type that crosses to the interface. Export with the test that
  `ts-rs` generates, into `app/src/ipc/bindings/`. Add to `check.sh`: run the export, then
  `git diff --exit-code app/src/ipc/bindings`.
- **Done when**: bindings are committed; changing a Rust field without regenerating fails the
  check. Check passes.

### M8-T3 Tauri shell

- **Needs**: M8-T2.
- **Spec**: `05` section 3.
- **Files**: `app/src-tauri/src/{lib.rs,commands.rs,sink.rs,tray.rs}`, `tauri.conf.json`,
  `capabilities/default.json`.
- **Do**: start `cv-app` with the Windows backend; `cv_command`, `cv_get_state`; the `UiSink`
  that emits events; tray; window destroy and rebuild; single instance; `--minimized`.
- **Done when**: CI `windows` job builds the installer. "Built, not validated (H2)". The agent
  cannot run this; keep the code small and read the Tauri sources for every API used.

### M8-T4 Front-end foundation

- **Needs**: M8-T2.
- **Spec**: `05` section 4.
- **Files**: `app/src/{ipc,store,components,styles,fixtures}`.
- **Do**: the store; `client.ts`; a mock that serves fixtures and animates meters; all components
  with Vitest tests; design tokens. Write all 20 fixtures as JSON that type-checks against the
  bindings (import them in a `.ts` file with `satisfies AppState`).
- **Done when**: component tests pass; a Playwright test renders a component gallery page for
  each fixture; the agent has looked at the screenshots. Check passes.

### M8-T5 Screens: Setup, Home, Pair

- **Needs**: M8-T4.
- **Spec**: `05` section 5.
- **Done when**: Playwright tests for fixtures `first-run`, `no-partner`, `discovered-untrusted`,
  `pairing-code`, `connected-uncalibrated`, `reconnecting`, `mic-unplugged` assert the key texts
  and that each button sends the expected command to the mock; screenshots reviewed. Check passes.

### M8-T6 Screens: Calibrate, Results

- **Needs**: M8-T4.
- **Done when**: tests for `cal-incoming`, `cal-countdown-i-talk`, `cal-recording-partner-talks`,
  `cal-step-failed`, `results-excellent`, `results-good`, `results-poor`; the countdown ring
  animates from `ms_left`; advice buttons send `apply_advice` and show Undo; screenshots reviewed.
  Check passes.

### M8-T7 Screens: Mic chain, Settings

- **Needs**: M8-T4.
- **Done when**: tests for `chain-on-partner-aware`, `chain-on-static-fallback`,
  `chain-cable-missing`, `settings`; every control sends the right `set_chain` or `set_settings`
  patch; Advanced is closed by default; screenshots reviewed. Check passes.

### M8-T8 Interface review pass

- **Needs**: M8-T5, M8-T6, M8-T7.
- **Do**: open every screenshot. Check: nothing clipped at 420 × 600; text contrast; focus order
  by keyboard in a Playwright test; all texts match `05`; no jargon. Fix what is found.
- **Done when**: a short review note is added to `docs/validation/ui-review-<date>.md` listing
  what was checked and changed.

### M8-T9 Hand over H2 (**STOP**)

- **Needs**: M8-T3, M8-T8; G2 answered.
- **Spec**: `07`, protocol H2.
- **Meanwhile**: M9-T1 to M9-T4.

### M8-T10 Take in the H2 results

- As M7-T6, for H2.

---

## M9. Call check, monitor, polish

### M9-T1 Call check analysis and loopback use

- **Needs**: M7-T1.
- **Spec**: DSP spec 7.
- **Files**: `crates/cv-core/src/callcheck.rs`.
- **Done when**: tests with synthetic envelopes: echo at -30 dB and 180 ms is found with level
  within 3 dB and delay within 10 ms; no echo gives `pass`; unrelated loud sound (game audio
  model: noise bursts) does not produce a false `fail` in 20 seeded runs. Check passes.

### M9-T2 Call check flow

- **Needs**: M9-T1, M8-T1.
- **Spec**: `05` section 5 (Call check). Add the two control messages `check_start { role, duration_ms }`
  and `check_result { role, result }` to `04` section 5 in the same commit.
- **Files**: `crates/cv-app/src/callcheck.rs`, `app/src/screens/CallCheck.tsx`.
- **Done when**: headless test with `SimBackend` where B's simulated Discord output contains A's
  voice at a set level gives `fail` with that level, and `pass` when the gate is on; screen tests
  for `call-check-pass` and `call-check-fail`. Check passes.

### M9-T3 Diagnostics and traces from the app

- **Needs**: M8-T1.
- **Spec**: `07` section 5.
- **Files**: `crates/cv-app/src/diagnostics.rs`, Settings screen.
- **Done when**: the exported file validates against the documented shape in a test; it contains
  no field named or shaped like audio samples (a test walks the JSON and fails on any array longer
  than 2000 numbers); trace recording from the app produces a file that `cv-probe replay` reads.
  Check passes.

### M9-T4 Tray, autostart, window lifetime

- **Needs**: M8-T3.
- **Do**: finish tray menu actions and tooltip; autostart toggle; verify in code review that no
  timer or task keeps a destroyed window alive.
- **Done when**: CI builds; "built, not validated (H3)".

### M9-T5 Hand over H3 (**STOP**) and M9-T6 take in the results

- **Spec**: `07`, protocol H3.

---

## M10. Release

### M10-T1 User documentation

- **Files**: `README.md`, `SECURITY.md`, `CHANGELOG.md`, `docs/img/*`.
- **Spec**: `08-release-and-licensing.md` sections 4 and 5.
- **Done when**: a person who has never seen the project can install and reach a calibrated mic
  chain by following the README only. The user confirms this by reading it.

### M10-T2 Licences

- **Spec**: `08` sections 1 to 3.
- **Files**: `THIRD_PARTY_NOTICES.md`, `about.toml`, `about.hbs`, `scripts/notices.sh`.
- **Done when**: the notices file is generated from the lock files, not written by hand; CI fails
  on a dependency whose licence is not in the allow list.

### M10-T3 Release workflow

- **Files**: `.github/workflows/release.yml`.
- **Do**: on a tag `v*`: build on Windows, attach the installer, `cv-probe.exe` and
  `SHA256SUMS.txt` to a draft GitHub release. The user publishes it.
- **Done when**: a tag `v0.1.0-rc.1` on the working branch produces a draft release with the
  three files.

### M10-T4 Signing decision (gate G3)

- **Spec**: `08` section 6.
- **Do**: present the options to the user with current facts checked on the day. Implement the
  chosen one.

### M10-T5 Release

- **Needs**: everything above; H0b, H1, H2, H3 repeated on the release candidate.
- **Done when**: the "done" list in `01-product-spec.md` section 7 is true and `v0.1.0` is tagged.

---

## M11. Optional and research

Not scheduled. Each needs its own short plan and a decisions entry before work starts.

| Item | Note |
|---|---|
| DeepFilterNet as a second noise suppressor | Dual MIT or Apache-2.0, code and weights. Not maintained since 2024. Needs a DSP thread because it is too slow for the capture callback. The detector stays on RNNoise |
| Per-process loopback for the call check | `wasapi` crate 0.28 has `new_application_loopback_client(process_id, include_tree)`. Removes the "pause game sound" step |
| Cancellation while both talk | Send the partner's audio over the LAN as a reference and run `aec3`. This breaks principle 3 (no audio leaves the PC) and needs an explicit decision by the user |
| Automatic updates | `tauri-plugin-updater` with GitHub releases |
| Opening the gate slightly before speech | Use spare delay to start the attack one frame early |
| Voice-probability assist | Require RNNoise's voice probability above a limit to open, to reject keyboard noise |
| Windows 10 support statement | Test on Windows 10 22H2 |
| Own virtual audio device | Needs a signed kernel driver. Out of reach for a hobby project |
