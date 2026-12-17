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
│  ├─ cv-probe/            command-line tool
│  └─ cv-rig/              test rig: two virtual PCs in one process (not shipped)
├─ app/
│  ├─ package.json  vite.config.ts  tsconfig.json  index.html
│  ├─ src/                 React interface
│  ├─ tests/               Vitest and Playwright
│  └─ src-tauri/           Tauri shell crate `couple-voice`
├─ testdata/
│  └─ traces/              real traces from the user's PCs (no audio)
├─ docs/
│  ├─ plan/                this plan; `reference/` holds the design simulation and a test vector
│  └─ validation/          results of hardware checks
└─ .github/workflows/      ci.yml, release.yml
```

## 3. Crates

| Crate | Does | May depend on | Builds on |
|---|---|---|---|
| `cv-core` | Levels, filters, statistics, noise suppression wrapper, calibration analysis, advice rules, gate, partner envelope, drift buffer, engine, level report and control message types, profile and trace formats, the clock trait | `nnnoiseless`, `rtrb`, `serde`, `serde_json`, `thiserror` | All |
| `cv-sim` | Signal generator, room model, two-PC world, network model, clock model, scenario runner, metrics | `cv-core` | All |
| `cv-net` | Identity, mDNS discovery, QUIC transport, pairing, trust store, peer manager | `cv-core`, `quinn`, `rustls`, `rcgen`, `mdns-sd`, `tokio`, `sha2`, `rand`, `bytes`, `rtrb`, `serde`, `serde_json`, `thiserror`, `tracing` | All |
| `cv-audio` | `AudioBackend` trait; `CpalBackend` (Windows); `FileBackend` and `SimBackend` (all); frame assembly, downmix, resampling; Windows input volume | `cv-core`, `rtrb`, `rubato`, `hound`, `thiserror`; on Windows also `cpal`, `windows`, `windows-core` | All (Windows backend only on Windows) |
| `cv-app` | Controller, app state, calibration orchestration, profiles, config, diagnostics, engine runner | `cv-core`, `cv-net`, `cv-audio`, `rtrb`, `tokio`, `serde`, `serde_json`, `thiserror`, `tracing`, `tracing-subscriber`, `directories`, `ts-rs` | All |
| `cv-probe` | Command-line front end to the same code. A library (`src/lib.rs`, all commands) plus a thin binary (`src/main.rs`), so tests can run two copies in one process | `cv-core`, `cv-net`, `cv-audio`, `cv-app`, `tokio`, `clap`, `anyhow`, `hound`, `serde_json` | All |
| `cv-rig` | Test rig, `publish = false`: one simulated sound card, one modelled room, two controllers, virtual users. Holds the two-PC tests of `cv-app` | `cv-app`, `cv-audio`, `cv-net`, `cv-sim`, `tokio`, `tempfile` | All |
| `couple-voice` (`app/src-tauri`) | Window, tray, commands and events to the interface | `cv-app`, `tauri` and plugins | Windows (CI). Not in the default workspace members |

Rules:

- `cv-core` and `cv-sim` have no threads, no I/O except reading and writing files given by path,
  and no wall clock. Time is a `u64` of microseconds passed in by the caller. The one exception is
  `cv_core::clock::MonotonicClock`, the clock the app hands to everything else (section 8).
- Test code may use more: `cv-app` takes `cv-sim` and `cv-probe` takes `cv-rig` as a
  dev-dependency; every crate may use `proptest`, `assert_no_alloc` and `tempfile` in tests, and
  `tokio` with `test-util`.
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
| `rand` | 0.10 | Nonces and session names only. Its API changed in 0.9 and again in 0.10: read the crate source before use |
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
| `assert_no_alloc` | 1.1 | Dev. Proves the real-time path does not allocate. Its licence is BSD-1-Clause, which the allow-list therefore includes |
| `tempfile` | 3.27 | Dev. Data folders for tests |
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
- One exception is known and accepted. The first frame that `nnnoiseless` processes on a new
  thread allocates once: its FFT plan and work buffers live in thread-local storage (`easyfft`),
  so they cannot be prepared from another thread. This happens in the first callback of a stream,
  before any audio that matters. Tests process one warm-up frame before the `assert_no_alloc`
  block.

Queues between threads (all `rtrb`, sizes are capacities):

| Queue | From → to | Item | Size | When full |
|---|---|---|---|---|
| Params | Controller → capture | `EngineParams` (Copy) | 8 | Controller retries on the next tick |
| Partner reports | Datagram reader → capture | `(Micros, LevelReport)` | 256 | Drop newest, count |
| Own reports | Capture → sender | `LevelReport` | 64 | Drop newest, count |
| Telemetry | Capture → controller | `Telemetry` (Copy) | 256 | Drop newest |
| Output | Capture → render | `OutFrame { samples: [f32; 480], silent: bool }` | 8 | Drop newest, count as overrun |
| Trace | Capture → trace task | `TraceItem` (Copy): the frame's levels, envelope and gate state, and up to 8 reports drained in this frame with their arrival offsets | 512 | Drop newest, count |
| Latency | Capture sinks → controller | `LatencyItem` (Copy): which stream, and the ten 1 ms levels of one frame | 512 | Drop newest |

The trace and latency queues are filled only while an atomic flag says a trace or a latency test
is running. The capture sink never formats text and never touches a file.

## 8. Interface contracts

These signatures are the contracts between tasks. Names and types may gain fields, but a change in
meaning needs an entry in `09-decisions.md`.

### `cv-core`

```rust
pub const SAMPLE_RATE: u32 = 48_000;
pub const FRAME: usize = 480;                 // 10 ms
pub type Frame = [f32; FRAME];
pub type Micros = u64;                        // monotonic, origin chosen by the caller

pub trait Clock: Send + Sync + 'static { fn now(&self) -> Micros; }
pub struct MonotonicClock { /* std::time::Instant taken at creation */ }   // the app's clock
pub struct ManualClock { /* AtomicU64 */ }                                  // tests: set(), advance()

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

**One clock per process.** The audio backend stamps captured frames with it, the network layer
stamps arriving level reports with it, and the controller uses it for every duration that is
compared with audio (calibration steps, the call check). The app creates one `MonotonicClock` and
passes it to all three. Tests pass a `ManualClock` that the simulated sound card advances. Mixing
two clocks would break the partner envelope, which compares report arrival times with frame times.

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
  complete frame. `now` is read from the backend's clock when the frame completes.
  `CpalBackend::new(clock: Arc<dyn Clock>)` takes the app's clock.

Test backends, on all platforms:

```rust
pub enum Pace { RealTime, Fast }      // Fast: as quickly as the processor allows

/// WAV files as capture devices; render output is written to WAV files.
/// Volume: range -34.5 to 0 dB, level -6 dB, steps of 0.5 dB, kept in memory; it does not change the samples.
pub struct FileBackend { /* ... */ }
impl FileBackend {
    pub fn new(inputs: Vec<(String, PathBuf)>, render_dir: PathBuf, clock: Arc<ManualClock>, pace: Pace) -> Arc<FileBackend>;
}

/// A virtual sound card. One instance can hold the devices of two virtual PCs.
pub type SimSource = Box<dyn FnMut(Micros, &mut Frame) + Send>;
pub struct SimBackend { /* ... */ }
impl SimBackend {
    pub fn new(clock: Arc<ManualClock>, pace: Pace) -> Arc<SimBackend>;
    pub fn add_input(&self, id: &str, name: &str, source: SimSource);
    pub fn add_output(&self, id: &str, name: &str);
    pub fn remove_device(&self, id: &str);     // open streams receive on_error(DeviceGone)
    pub fn restore_device(&self, id: &str);
    // added in M7-T1:
    pub fn rendered(&self, output_id: &str) -> Vec<f32>;        // what the device has played, last 60 s
    pub fn set_render_ppm(&self, output_id: &str, ppm: f64);    // above 0: the device consumes faster than capture produces; below 0: slower
    pub fn route(&self, from_output: &str, to: RouteTo, delay_ms: u32, gain_db: f32);
}
pub enum RouteTo { Input(String), Loopback(String) }   // a capture device, or what loopback hears on an output
```

How `SimBackend` runs: one thread per instance. Each tick it advances the `ManualClock` by
10 000 µs, then, in order of device ID, asks every open input's source for one frame and hands it
to that stream's sink, then lets every open render stream fill its next 480 samples (479 or 481
now and then when a ppm offset is set). `route` sends what an output played, delayed and scaled,
either into an input's next frames (the virtual cable, for the latency test) or to the loopback of
another output (a stand-in for Discord, for the call check). Each input has a
volume in memory (range -34.5 to 0 dB, start -6 dB, steps of 0.5 dB); changing it scales the
source's samples by the same number of dB, so tests can check that a volume change is followed.

The sources are plain closures, so `cv-audio` does not depend on `cv-sim`. Tests take the closures
from `cv_sim::duplex` (two microphones in one modelled room) or write their own.

`Pace::RealTime`: tick `k` is due `k · 10 ms` after the start, on the system's monotonic clock,
and the thread sleeps until a tick is due. When it wakes late (a busy machine, or a system timer
that is coarser than 10 ms) it runs the late tick at once, but never more than two ticks without a
sleep of at least 5 ms between them. Simulated time then keeps up with real time on average, and
a report always has real time to cross the socket before the frame that needs it. `FileBackend`
paces its frames the same way.

`Pace::Fast` is only for tests without a network link: over a real socket a report needs real time
to arrive, and at `Fast` pace that would look like a link that is seconds late. See
`07-testing-and-validation.md` section 2.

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
    pub fn stats(&self) -> LinkStats;                     // rtt, reports_sent, reports_received, reports_dropped_local
    pub async fn closed(&self) -> CloseReason;
    pub fn close(&self, reason: &str);
}

/// What pairing needs from a link. `Link` implements it; tests use an in-memory pair of channels,
/// so the pairing logic and its 120 s time-out run on paused tokio time without a socket.
pub trait ControlChannel: Send + Sync {
    fn role(&self) -> Role;
    fn local_fingerprint(&self) -> [u8; 32];
    fn peer_fingerprint(&self) -> [u8; 32];
    fn send_control(&self, msg: &ControlMsg) -> impl Future<Output = Result<(), NetError>> + Send;
    fn recv_control(&self) -> impl Future<Output = Result<ControlMsg, NetError>> + Send;
}

pub struct PairingSession<'a, C: ControlChannel> { /* ... */ }
impl<'a, C: ControlChannel> PairingSession<'a, C> {
    pub fn code(&self) -> &str;                               // six digits
    /// Sends this side's answer and waits for the other's. `Ok(true)` when both accepted.
    pub async fn confirm(self, accept: bool) -> Result<bool, NetError>;
}
pub async fn pair_initiator<C: ControlChannel>(link: &C) -> Result<PairingSession<'_, C>, NetError>;
pub async fn pair_responder<C: ControlChannel>(link: &C) -> Result<PairingSession<'_, C>, NetError>;

/// One task that owns the node, the trust store, discovery and at most one link.
pub struct PeerConfig {
    pub identity: Identity, pub trust_path: PathBuf, pub name: String,
    pub port: u16, pub enable_discovery: bool, pub clock: Arc<dyn Clock>,
}
pub enum PeerCommand {
    Connect(Target),               // Target::Instance(id) or Target::Addr(SocketAddr)
    Disconnect, PairAnswer(bool), Forget(String), Send(ControlMsg), SetHello(HelloInfo),
}
pub enum PeerEvent {
    Discovered(Vec<PeerAd>), Connecting { target: String },
    PairingCode { peer_name: String, code: String }, PairingProgress { i_accepted: bool, they_accepted: bool },
    Connected { partner: HelloInfo }, Control(ControlMsg),
    Disconnected { reason: CloseReason, will_retry: bool },
    Trusted(Vec<TrustedPeer>),     // at start and after every change: instance_id, name, last_seen_utc
}
pub struct PeerManager;
impl PeerManager {
    pub async fn start(config: PeerConfig) -> Result<(PeerHandle, mpsc::Receiver<PeerEvent>), NetError>;
}
impl PeerHandle {                                             // Clone
    pub fn send(&self, command: PeerCommand);
    pub fn local_port(&self) -> u16;
    pub fn stats(&self) -> Option<LinkStats>;
    pub fn report_sender(&self) -> ReportSender;              // ReportSender::send(&LevelReport) never blocks
    /// Reports from a trusted partner are stamped with `clock.now()` on arrival and pushed here.
    pub fn set_report_sink(&self, sink: rtrb::Producer<(Micros, LevelReport)>);
}
```

`cv-app` and `cv-probe` talk to the network only through `PeerHandle` and `PeerEvent`.

### `cv-app`

```rust
pub trait UiSink: Send + Sync + 'static {
    fn state(&self, state: &AppState);       // full snapshot, sent on change, at most 10 per second
    fn meters(&self, meters: &Meters);       // 30 per second while a stream runs
    fn notice(&self, notice: &Notice);       // one-off messages
}
pub struct AppDeps {
    pub audio: Arc<dyn AudioBackend>,
    pub clock: Arc<dyn Clock>,               // the same clock the audio backend was built with
    pub data_dir: PathBuf,
    pub ui: Arc<dyn UiSink>,
    pub port: u16,                           // 0 in tests: any free port
    pub enable_discovery: bool,
    pub cal_timing: CalTiming,               // step lengths; the default is the DSP spec's table
    pub noise_suppressor: NsFactory,         // `Rnnoise` in the app; tests pass `DelayOnly`
}
pub type NsFactory = Arc<dyn Fn() -> Box<dyn NoiseSuppressor> + Send + Sync>;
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
| `identity.json` | Certificate and private key (DER, as hexadecimal text). Created on first run. Never leaves the PC |
| `config.json` | Display name, chosen devices, mode, gate preset and overrides, window options. `schema: 1` |
| `peers.json` | Trusted partners: instance ID, name, fingerprint, last address, `last_seen_utc` |
| `profiles/<my-mic>__<peer>__<peer-mic>.json` | One calibration result. `<my-mic>` and `<peer-mic>` are the 8-character `id_hash` of the two microphones' device IDs; `<peer>` is the partner's 16-character `instance_id` |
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
- `cv_app::logging::init(data_dir)` sets it up once per process, for the app and for `cv-probe`:
  a subscriber whose writer appends to `logs/cv.log`, moves it to `cv.1.log` (and so on up to
  `cv.4.log`) when it passes 1 MB, and keeps the last 200 lines in memory for the diagnostics
  export. The writer is a few dozen lines of our own; no rotation crate is added.
- Dates and times that the tools write (file names, reports, `created_utc`) are UTC, formatted by
  `cv_core::util::utc_iso` and `utc_compact` from seconds since 1970. Where a person reads one,
  it is followed by "UTC". No date crate is added.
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

This catches type errors in the Windows backend in seconds. `check.sh` also lints the Tauri crate
for Windows after the front-end build (D42); that works as long as `ring` is not in its graph.
`cv-net`, `cv-app` and `cv-probe` are checked for Windows only by the `windows` CI job.
