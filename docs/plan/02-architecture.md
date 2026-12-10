# 02. Architecture

## 1. Guiding idea

Everything that can be wrong in an interesting way (signal processing, analysis, protocol, app
logic) is plain Rust with no devices, no sockets it does not own, and no clock it does not get
passed. That code is tested on Linux. Everything that touches Windows is a thin layer around it.

## 2. Repository layout

```
Couple-voice/
├─ AGENTS.md  CLAUDE.md  README.md  PLAN.md  LICENSE  CHANGELOG.md
├─ SECURITY.md  THIRD_PARTY_NOTICES.md  deny.toml
├─ Cargo.toml              workspace
├─ Cargo.lock              committed
├─ rust-toolchain.toml
├─ rustfmt.toml
├─ scripts/
│  ├─ check.sh             everything an agent can verify on Linux
│  └─ check-windows.sh     type-check of Windows-only code from Linux
├─ crates/
│  ├─ cv-core/             signal processing, analysis, advice, engine, protocol types
│  ├─ cv-sim/              two-talker room and network simulation, acceptance tests
│  ├─ cv-net/              identity, discovery, pairing, transport
│  ├─ cv-audio/            audio backend trait, Windows backend, test backends
│  ├─ cv-app/              app logic without any interface toolkit
│  └─ cv-probe/            command-line tool
├─ app/
│  ├─ package.json  vite.config.ts  tsconfig.json  index.html
│  ├─ src/                 React interface
│  ├─ tests/               Vitest and Playwright
│  └─ src-tauri/           Tauri shell crate `couple-voice`
├─ testdata/
│  └─ traces/              real traces from the user's PCs (no audio)
├─ docs/
│  ├─ plan/                this plan
│  └─ validation/          results of hardware checks
└─ .github/workflows/      ci.yml, release.yml
```

## 3. Crates

| Crate | Does | May depend on | Builds on |
|---|---|---|---|
| `cv-core` | Levels, filters, statistics, noise suppression wrapper, calibration analysis, advice rules, gate, partner envelope, drift buffer, engine, level report and control message types, profile and trace formats | `nnnoiseless`, `serde`, `serde_json`, `thiserror` | All |
| `cv-sim` | Signal generator, room model, network model, clock model, scenario runner, metrics | `cv-core` | All |
| `cv-net` | Identity, mDNS discovery, QUIC transport, pairing, trust store | `cv-core`, `quinn`, `rustls`, `rcgen`, `mdns-sd`, `tokio`, `sha2`, `rand`, `bytes` | All |
| `cv-audio` | `AudioBackend` trait; `CpalBackend` (Windows); `FileBackend` and `SimBackend` (all); frame assembly, downmix, resampling; Windows input volume | `cv-core`, `rtrb`, `rubato`, `hound`; on Windows also `cpal`, `windows`, `windows-core` | All (Windows backend only on Windows) |
| `cv-app` | Controller, app state, calibration orchestration, profiles, config, diagnostics, engine runner | `cv-core`, `cv-net`, `cv-audio`, `tokio`, `serde`, `tracing`, `ts-rs` | All |
| `cv-probe` | Command-line front end to the same code | `cv-core`, `cv-net`, `cv-audio`, `cv-app`, `clap`, `anyhow` | All |
| `couple-voice` (`app/src-tauri`) | Window, tray, commands and events to the interface | `cv-app`, `tauri` and plugins | Windows (CI). Not in the default workspace members |

Rules:

- `cv-core` and `cv-sim` have no threads, no I/O except reading and writing files given by path,
  and no wall clock. Time is a `u64` of microseconds passed in by the caller.
- `cv-audio` must not depend on `cv-net`. This keeps it type-checkable for Windows from Linux
  (see appendix A).
- `unsafe` is allowed only in `cv-audio/src/windows/`. Every other crate has
  `#![forbid(unsafe_code)]`.
- `cpal` is a dependency under `[target.'cfg(windows)'.dependencies]` only, so Linux builds need no
  ALSA headers.

## 4. Dependencies

These versions were the latest stable on 2026-12-10. The first eight rows were compiled in the
probes of appendix A. Use these or newer patch releases. A new dependency needs an entry in
`09-decisions.md` and must pass the licence check.

| Crate | Version | Notes |
|---|---|---|
| `cpal` | 0.18.2 | Windows only. Pins `windows` 0.62 |
| `windows`, `windows-core` | 0.62 | Same version as `cpal` uses. Do not use a newer one |
| `nnnoiseless` | 0.5.2 | `default-features = false` |
| `rubato` | 5.1.0 | Only for microphones whose native rate is not 48 kHz |
| `rtrb` | 0.4.1 | Lock-free single-producer single-consumer ring |
| `quinn` | 0.11.12 | `default-features = false, features = ["runtime-tokio", "rustls-ring"]` |
| `rustls` | 0.23.48 | `default-features = false, features = ["ring", "std"]` |
| `rcgen` | 0.14.12 | `default-features = false, features = ["ring", "pem"]` |
| `mdns-sd` | 0.22.1 | |
| `sha2` | 0.10 | 0.11 exists; the probe used 0.10 |
| `tokio` | 1.54 | `rt-multi-thread, macros, time, sync, net, io-util` |
| `bytes` | 1.12 | |
| `rand` | 0.10 | |
| `serde`, `serde_json` | 1.0 | |
| `thiserror` | 2.0 | Libraries |
| `anyhow` | 1.0 | Binaries only |
| `tracing`, `tracing-subscriber` | 0.1, 0.3 | |
| `hound` | 3.5 | WAV files for tests and `cv-probe record` |
| `clap` | 4.6 | `cv-probe` only |
| `directories` | 6.0 | Data folder |
| `ts-rs` | 12.0 | TypeScript types from Rust types |
| `tauri` | 2.13 | With `tray-icon` |
| `tauri-build` | 2.8 | |
| `tauri-plugin-single-instance` | 2.5 | |
| `tauri-plugin-autostart` | 2.7 | |
| `tauri-plugin-opener` | 2.7 | |
| `tauri-plugin-dialog` | 2.9 | |
| `proptest` | 1.12 | Dev |
| `assert_no_alloc` | 1.1 | Dev. Proves the real-time path does not allocate |
| `criterion` | 0.8 | Dev, optional |

Front end: use the versions that the official Vite `react-ts` template installs on the day M0 is
done, and record them in `app/package.json`. For reference, on 2026-12-10 the latest were React
19.3, Vite 8.4, TypeScript 7.0, Vitest 5.1, `@playwright/test` 1.65, Zustand 5.1,
`@tauri-apps/api` 2.13 and `@tauri-apps/cli` 2.13. If TypeScript 7 breaks a tool, pin TypeScript to
the newest 5.x and note it in `09-decisions.md`. Package manager: pnpm.

Not allowed: anything under GPL or LGPL, and any crate that downloads code or models at build or
run time.

## 5. Workspace configuration

`Cargo.toml` at the root:

```toml
[workspace]
resolver = "3"
members = ["crates/*", "app/src-tauri"]
default-members = ["crates/*"]

[workspace.package]
edition = "2024"
license = "MIT"
version = "0.1.0"
rust-version = "1.90"

[workspace.lints.rust]
unsafe_code = "deny"          # cv-audio overrides this for its windows module only
missing_debug_implementations = "warn"

[workspace.lints.clippy]
all = { level = "warn", priority = -1 }
unwrap_used = "warn"
expect_used = "warn"
panic = "warn"

[profile.release]
opt-level = 3
lto = "thin"
codegen-units = 1
strip = true
panic = "abort"

[profile.dev.package."*"]
opt-level = 2                  # dependencies fast enough for audio in debug builds
```

`rust-toolchain.toml`:

```toml
[toolchain]
channel = "1.97.0"
components = ["rustfmt", "clippy"]
targets = ["x86_64-pc-windows-msvc"]
```

`default-members` leaves out `app/src-tauri`, so `cargo build`, `cargo test` and `cargo clippy` at
the root work on Linux without WebKit packages. The Tauri crate is built with
`cargo build -p couple-voice` on Windows, or through `pnpm tauri build`.

Tests may use `unwrap` and `expect`: put `#![cfg_attr(test, allow(clippy::unwrap_used, clippy::expect_used, clippy::panic))]`
at the top of each crate.

## 6. Data flow

### Monitor mode (Advisor, calibration)

```
 microphone ──► capture callback ──► frame assembler ──► Engine.process ──► (output discarded)
                                                            │   ▲
                                          level report ◄────┘   └──── partner reports
                                                │                         ▲
                                          sender thread             datagram reader task
                                                │                         │
                                                └──────── QUIC link ──────┘
```

### Process mode (mic chain)

```
 microphone ─► capture callback ─► frame assembler ─► Engine.process ─► output queue ─► render callback ─► CABLE Input
                                                         │   ▲              (drift buffer)                     │
                                                 reports ▼   │ reports                                         ▼
                                                      QUIC link                                    Discord reads CABLE Output
```

Inside `Engine.process`, for each 10 ms frame:

```
 input ─► high-pass 100 Hz ─► RNNoise ─► delay line (W) ─► gate gain ─► output gain ─► limiter ─► output
              │                 │                              ▲
              ▼                 ▼                              │
          raw level        detector level ─► gate logic ◄── partner envelope ◄── reports
```

The detector always uses the RNNoise output, whether or not noise suppression is switched on for
the audio. When it is switched off, the audio path takes the high-passed signal through a delay of
the same length instead.

## 7. Threads

| # | Thread | Owner | Does | Real-time rules apply |
|---|---|---|---|---|
| 1 | Capture callback | `cpal` | Downmix, resample if needed, assemble frames, `Engine.process`, push output frame, push report, push telemetry, unpark thread 3 | Yes |
| 2 | Render callback | `cpal` | Pull from the output queue, duplicate mono to all channels | Yes |
| 3 | Report sender | `cv-app` | Parked. On wake: drain the report ring, `Link::send_report` | No |
| 4 | Tokio workers (2) | `cv-app` | QUIC driver, control stream, datagram reader, discovery events, controller, timers | No |
| 5 | mDNS | `mdns-sd` | Its own thread | No |
| 6 | Interface | Tauri | Window, tray, WebView2 | No |

Real-time rules for threads 1 and 2:

- No heap allocation, no `Mutex`, no channel that can block, no logging, no file or network call.
- Allowed: reading the monotonic clock, `Thread::unpark`, atomics, `rtrb` push and pop.
- All buffers are allocated before the stream starts.
- A test wraps the per-frame path in `assert_no_alloc` (see `07-testing-and-validation.md`).

Queues between threads (all `rtrb`, sizes are capacities):

| Queue | From → to | Item | Size | When full |
|---|---|---|---|---|
| Params | Controller → capture | `EngineParams` (Copy) | 8 | Controller retries on the next tick |
| Partner reports | Datagram reader → capture | `(Micros, LevelReport)` | 256 | Drop newest, count |
| Own reports | Capture → sender | `LevelReport` | 64 | Drop newest, count |
| Telemetry | Capture → controller | `Telemetry` (Copy) | 256 | Drop newest |
| Output | Capture → render | `OutFrame { samples: [f32; 480], silent: bool }` | 8 | Drop newest, count as overrun |

## 8. Interface contracts

These signatures are the contracts between tasks. Names and types may gain fields, but a change in
meaning needs an entry in `09-decisions.md`.

### `cv-core`

```rust
pub const SAMPLE_RATE: u32 = 48_000;
pub const FRAME: usize = 480;                 // 10 ms
pub type Frame = [f32; FRAME];
pub type Micros = u64;                        // monotonic, origin chosen by the caller

pub trait NoiseSuppressor: Send {
    /// Returns the voice probability, 0.0 to 1.0.
    fn process(&mut self, input: &Frame, output: &mut Frame) -> f32;
    fn delay_samples(&self) -> usize;         // 480 for RNNoise
    fn reset(&mut self);
}
pub struct Rnnoise { /* nnnoiseless::DenoiseState */ }
pub struct DelayOnly { /* same delay, signal unchanged, probability 1.0; for tests */ }

pub struct Engine { /* ... */ }
impl Engine {
    pub fn new(params: EngineParams, ns: Box<dyn NoiseSuppressor>) -> Self;
    pub fn set_params(&mut self, params: EngineParams);
    /// Every report from the partner, in arrival order. `arrival` uses the same clock as `now`.
    pub fn push_report(&mut self, arrival: Micros, report: &LevelReport);
    /// One captured frame in, one output frame out. `now` is when the input frame was complete.
    pub fn process(&mut self, now: Micros, input: &Frame, output: &mut Frame) -> FrameOutcome;
    pub fn counters(&self) -> EngineCounters;
}
pub struct FrameOutcome { pub report: LevelReport, pub telemetry: Telemetry, pub silent: bool }
```

`EngineParams`, `LevelReport`, `Telemetry`, `Profile` and the analysis functions are specified in
`03-dsp-spec.md`. Control messages are specified in `04-network-protocol.md`.

### `cv-audio`

```rust
pub struct DeviceInfo {
    pub id: String,            // cpal DeviceId string; on Windows the WASAPI endpoint ID
    pub name: String,
    pub direction: Direction,  // Input or Output
    pub is_default: bool,
    pub channels: u16,
    pub sample_rate: u32,
    pub sample_format: String,
}
pub struct VolumeInfo { pub level_db: f32, pub scalar: f32, pub min_db: f32, pub max_db: f32, pub step_db: f32, pub muted: bool }

/// Called on the audio thread. Real-time rules apply to implementations.
pub trait CaptureSink: Send + 'static {
    fn on_frame(&mut self, now: Micros, frame: &Frame);   // 48 kHz mono
    fn on_error(&mut self, error: AudioError);
}
pub trait RenderSource: Send + 'static {
    fn fill(&mut self, out: &mut [f32]);                  // 48 kHz mono, any length
}
pub trait StreamHandle: Send { fn stop(self: Box<Self>); }

pub trait AudioBackend: Send + Sync {
    fn devices(&self) -> Result<Vec<DeviceInfo>, AudioError>;
    fn open_capture(&self, id: &str, sink: Box<dyn CaptureSink>) -> Result<Box<dyn StreamHandle>, AudioError>;
    fn open_loopback(&self, output_id: &str, sink: Box<dyn CaptureSink>) -> Result<Box<dyn StreamHandle>, AudioError>;
    fn open_render(&self, id: &str, source: Box<dyn RenderSource>) -> Result<Box<dyn StreamHandle>, AudioError>;
    fn volume(&self, id: &str) -> Result<VolumeInfo, AudioError>;
    fn set_volume_scalar(&self, id: &str, scalar: f32) -> Result<(), AudioError>;
}
```

Windows backend notes:

- Capture opens the device with `default_input_config()`. Capture streams accept only the native
  format. The backend downmixes to mono by averaging channels and resamples to 48 kHz with
  `rubato::Fft` when the native rate differs.
- Render asks for 48 kHz, 2 channels, `f32`. `cpal` 0.18 lets Windows convert for output streams.
- Loopback is an input stream built on an output device.
- `volume` and `set_volume_scalar` open the endpoint on the calling thread for each call
  (`CoInitializeEx`, `GetDevice`, `Activate`). No COM object is stored or sent across threads.
- The frame assembler collects samples into 480-sample frames and calls `on_frame` once per
  complete frame. `now` is read from the monotonic clock when the frame completes.

`FileBackend` plays WAV files as capture devices and writes render output to WAV, at real-time or
as fast as possible. `SimBackend` is driven by `cv-sim`. Both exist on all platforms.

### `cv-net`

```rust
pub struct Identity { /* certificate, private key */ }
impl Identity {
    pub fn load_or_create(path: &Path) -> Result<Identity, NetError>;
    pub fn fingerprint(&self) -> [u8; 32];     // SHA-256 of the certificate DER
    pub fn instance_id(&self) -> String;       // first 16 hex characters of the fingerprint
}

pub struct PeerAd { pub instance_id: String, pub name: String, pub addrs: Vec<SocketAddr>, pub proto: u16 }
pub enum DiscoveryEvent { Found(PeerAd), Lost { instance_id: String } }
pub struct Discovery { /* ... */ }
impl Discovery {
    pub fn start(identity: &Identity, name: &str, port: u16) -> Result<(Discovery, mpsc::Receiver<DiscoveryEvent>), NetError>;
    pub fn stop(self);
}

pub struct Node { /* one QUIC endpoint, both dials and accepts */ }
impl Node {
    pub async fn bind(identity: Identity, port: u16) -> Result<Node, NetError>;
    pub fn local_port(&self) -> u16;
    pub async fn connect(&self, addr: SocketAddr) -> Result<Link, NetError>;
    pub async fn accept(&self) -> Result<Link, NetError>;
}

pub struct Link { /* connection, control stream */ }
impl Link {
    pub fn peer_fingerprint(&self) -> [u8; 32];
    pub fn role(&self) -> Role;                           // Initiator or Responder
    pub async fn send_control(&self, msg: &ControlMsg) -> Result<(), NetError>;
    pub async fn recv_control(&self) -> Result<ControlMsg, NetError>;
    pub fn send_report(&self, report: &LevelReport) -> Result<(), NetError>;   // never blocks
    pub async fn recv_report(&self) -> Result<LevelReport, NetError>;
    pub fn stats(&self) -> LinkStats;                     // RTT, lost datagrams
    pub async fn closed(&self) -> CloseReason;
    pub fn close(&self, reason: &str);
}

pub async fn pair(link: &Link) -> Result<PairingCode, NetError>;   // runs the exchange, returns the 6 digits
```

### `cv-app`

```rust
pub trait UiSink: Send + Sync + 'static {
    fn state(&self, state: &AppState);       // full snapshot, sent on change, at most 10 per second
    fn meters(&self, meters: &Meters);       // 30 per second while a stream runs
    fn notice(&self, notice: &Notice);       // one-off messages
}
pub struct AppDeps {
    pub audio: Arc<dyn AudioBackend>,
    pub data_dir: PathBuf,
    pub ui: Arc<dyn UiSink>,
    pub port: u16,
    pub enable_discovery: bool,
}
pub struct App;
impl App { pub async fn start(deps: AppDeps) -> Result<AppHandle, AppError>; }
impl AppHandle {
    pub fn send(&self, command: Command);
    pub async fn shutdown(self);
}
```

`Command`, `AppState`, `Meters` and `Notice` are specified in `05-app-and-ui-spec.md`.

## 9. Files on disk

Data folder: `%APPDATA%\CoupleVoice\` (from `directories::ProjectDirs::from("", "", "CoupleVoice")`).
`cv-probe` and the app share it, so a pairing made with one works in the other.

| File | Content |
|---|---|
| `identity.json` | Certificate and private key (DER, base64). Created on first run. Never leaves the PC |
| `config.json` | Display name, chosen devices, mode, gate preset and overrides, window options. `schema: 1` |
| `peers.json` | Trusted partners: instance ID, name, fingerprint, last address |
| `profiles/<my-mic>__<peer>__<peer-mic>.json` | One calibration result. Names are 8-character hashes |
| `traces/<date>-<time>.cvtrace` | Level traces the user recorded |
| `logs/cv.log` | Rotating log, 5 files of 1 MB |

All JSON files carry a `schema` number. On load, an unknown higher number is an error shown to the
user; a lower number is migrated. Writes go to a temporary file in the same folder followed by a
rename.

## 10. Errors and logging

- Library crates define one error enum each with `thiserror`. No `unwrap` or `expect` outside tests.
- Every error that reaches the user has a short plain-language message and a stable code such as
  `AUDIO_DEVICE_GONE`. Codes are listed in `05-app-and-ui-spec.md`.
- Logging uses `tracing`. Default level `info`. Nothing is logged from threads 1 and 2. Counters
  from those threads reach the log through telemetry, once per second at most.
- Logs never contain audio samples, and never contain the private key.

## 11. Continuous integration

One workflow, `.github/workflows/ci.yml`, triggered on every push and pull request.

| Job | Runner | Steps |
|---|---|---|
| `linux` | `ubuntu-latest` | `./scripts/check.sh` (format, clippy, tests, licence check, interface lint, unit tests, build, Playwright mock tests) |
| `windows` | `windows-latest` | `cargo test --workspace --exclude couple-voice`, `cargo build --release -p cv-probe`, `pnpm install`, `pnpm tauri build`; upload `cv-probe.exe` and the installer as artifacts |

Agents read results with the REST API, which works in every session type:

```bash
gh api "repos/{owner}/{repo}/actions/runs?branch=$(git branch --show-current)&per_page=3" \
  --jq '.workflow_runs[] | [.id, .status, .conclusion, .head_sha[0:7]] | @tsv'
gh api "repos/{owner}/{repo}/actions/runs/RUN_ID/jobs" --jq '.jobs[] | [.id, .name, .conclusion] | @tsv'
gh api "repos/{owner}/{repo}/actions/jobs/JOB_ID/logs" | tail -n 80
```

The user downloads artifacts from the run page in the Actions tab.

## 12. Checking Windows-only code from Linux

```bash
./scripts/check-windows.sh
# which runs:
cargo check -p cv-audio --target x86_64-pc-windows-msvc
cargo clippy -p cv-audio --target x86_64-pc-windows-msvc -- -D warnings
```

This catches type errors in the Windows backend in seconds. It cannot check `cv-net`, `cv-app`,
`cv-probe` or the Tauri crate for Windows, because `ring` needs the Microsoft linker tools. Those
are checked by the `windows` CI job.
