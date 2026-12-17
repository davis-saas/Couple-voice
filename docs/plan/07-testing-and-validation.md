# 07. Testing and validation

## 1. Layers

| Layer | Where | Runs in | Proves |
|---|---|---|---|
| Unit and table-driven tests | Every crate, next to the code | `check.sh`, CI both jobs | Each formula and rule |
| Property tests (`proptest`) | `cv-core`, `cv-audio` | Same | Invariants over random input |
| No-allocation tests | `crates/*/tests/no_alloc.rs` | Same | The real-time path does not allocate |
| Reference vector | `crates/cv-core/tests/gate_vector.rs` | Same | The gate makes the same 6000 decisions as the design model |
| State-machine tests on virtual time | `cv-app` (calibration, call check) | Same | Every branch of a guided flow, without audio or network |
| Simulation acceptance | `crates/cv-sim/tests` | Same, release mode | The gate meets its targets in modelled rooms and networks |
| Trace replay | `crates/cv-core/tests`, `testdata/traces` | Same | The gate behaves on the user's real level data |
| Localhost integration | `cv-net`, `cv-app` | Same | Pairing, link, reconnection, the runner between two copies |
| Two virtual PCs | `crates/cv-rig/tests` | Same | Two whole controllers with a simulated sound card and room: pair, calibrate, mic chain, call check |
| Command-line tool | `crates/cv-probe/tests` | Same | The built binary for `solo`; the two-PC commands in one process on the rig |
| Component tests (Vitest) | `app/src` | Same | Components render state correctly |
| Mock end-to-end (Playwright) | `app/tests` | Same | Every screen in every fixture; commands sent on clicks |
| Windows type-check | `scripts/check-windows.sh` | `check.sh` | Windows backend compiles |
| Windows build | CI `windows` job | CI | Everything builds and unit tests pass on Windows |
| Hardware checks H0a to H3 | The user's two PCs | By hand | It works with real microphones, a real room and Discord |

## 2. Rules for tests

- **Deterministic input.** Every random source takes a seed. No sound devices, no network beyond
  `127.0.0.1`, no internet.
- **Two kinds of time, never mixed.**
  - *Virtual time* is the default. Pure code takes time as an argument or from a `ManualClock`.
    Network timers in `cv-net` unit tests use tokio's paused time. A test without a network link
    may run a `SimBackend` or `FileBackend` at `Pace::Fast`. Such tests assert exact values.
  - *Real time* is used only where a real localhost link is part of the test (`cv-net`
    integration, the runner, `cv-rig`). Reports then travel in real time, so the audio must too:
    the backend runs at `Pace::RealTime`. A `Fast` backend with a real link is forbidden, because
    reports would look seconds late to the receiver. Real-time tests assert bounds, not exact
    values, wait with a time-out for a condition instead of sleeping for a fixed time, and state
    their bound in the task. Calibration in these tests uses the short `CalTiming` of the task.
- **Budgets.** Unit tests of a crate finish in 60 seconds. A real-time test file states its
  budget in its task (the longest is 150 seconds). The budgets of all real-time files add up to
  about 18 minutes; they are upper limits, and the expected time is about half. To stay there, a
  rig test file sets up and calibrates one rig and checks several things on it, instead of
  calibrating once per test. The aim for all of `check.sh` on CI is under 25 minutes; this was
  not measured during planning. If it grows past that, add a line under Follow-ups in
  `STATUS.md` rather than removing tests.
- **Thresholds are findings.** A failing acceptance threshold is not an obstacle to remove. See
  `AGENTS.md`, rule 2. For real-time tests the bounds were chosen away from both the expected value
  and the value a broken build gives; where the reference model gave numbers, the task quotes
  them. If a bound fails on a loaded machine, report the measured numbers instead of widening it.
- **Skips are visible.** A test that needs something the environment may lack (multicast) skips
  with a printed reason, and fails only when an environment variable asks for strictness.
- **No samples in output.** Tests print levels and counters, never audio.

### No-allocation test pattern

One file per crate, because a global allocator can be set once per test binary.

```rust
// crates/cv-core/tests/no_alloc.rs
use assert_no_alloc::{assert_no_alloc, AllocDisabler};

#[global_allocator]
static ALLOC: AllocDisabler = AllocDisabler;

#[test]
fn engine_process_does_not_allocate() {
    // build everything first: this part may allocate
    let mut engine = make_engine();
    let input = [0.01f32; 480];
    let mut output = [0.0f32; 480];
    // one warm-up frame: nnnoiseless allocates its FFT plan on the first frame of a thread
    engine.process(0, &input, &mut output);
    assert_no_alloc(|| {
        for i in 1..1000u64 {
            engine.process(i * 10_000, &input, &mut output);
        }
    });
}
```

## 3. Simulation scenarios and thresholds

Implemented in M6-T6. Conversation model, room model and metrics are those of
`reference/gate_sim.py`; `appendix-b-simulation.md` lists the reference results.

Metric definitions:

- **Bleed-only frame**: the partner's voice is audible at this microphone (bleed level at least
  3 dB above the noise `n99`), own speech is not active, and own speech was not active in the
  previous 250 ms.
- **Leak**: share of bleed-only frames in which the gate is open.
- **Own energy passed**: share of the energy of own clean speech that falls in frames where the
  gate is open. "All" counts every own-speech frame; "overlap" counts only frames where bleed is
  audible at the same time.

`Telemetry.frame` is the index of the frame the decision applies to, so metrics line up with the
input signals without knowing the engine's delay.

Each row runs seeds 0, 1 and 2, 180 simulated seconds each, and must hold on the mean. `w_ms` is
set by the scenario: the calibration pairs frames with it and the engines run with it. Only S11
lets the calibration find the wait time itself.

| ID | Coupling | Link (delay ± jitter, loss) | `w_ms` | Preset | Leak at most | Own energy, all, at least | Own energy, overlap, at least |
|---|---|---|---|---|---|---|---|
| S1 | -25 dB | 8 ± 3 ms, 0% | 20 | Strict | 0.5% | 99% | 97% |
| S2 | -18 dB | 8 ± 3 ms, 0% | 20 | Strict | 0.5% | 98% | 95% |
| S3 | -12 dB | 8 ± 3 ms, 0% | 20 | Strict | 1% | 93% | 85% |
| S4 | -8 dB | 8 ± 3 ms, 0% | 20 | Strict | 1% | 87% | 72% |
| S5 | -12 dB | 8 ± 3 ms, 0% | 20 | Relaxed | 3% | 97% | 94% |
| S6 | -12 dB | 8 ± 3 ms, 5% | 20 | Strict | 1% | 93% | 85% |
| S7 | -12 dB | 15 ± 10 ms, 2% | 30 | Strict | 2% | 93% | 85% |

Further scenarios with their own assertions:

| ID | Setup | Must hold |
|---|---|---|
| S8 | S2, but the engine uses the static threshold only | Leak is at least 5%, and at least 10 times the S2 leak. This guards the reason the project exists |
| S9 | S2 with the link cut from second 60 to second 90 | During the cut the engine reports `partner_mode = false` within 120 ms of the last report and behaves as S8; after the cut `partner_mode` returns with the first report; thresholds of S2 hold outside the cut |
| S10 | S2; at second 60 the partner's input volume drops 10 dB and its `norm_offset_db` is set to -10 | Thresholds of S2 hold over the whole run |
| S11 | -12 dB, link 60 ± 20 ms | Calibration estimates a lag of at least 5 frames, sets `w_ms` to 60 and produces `A-LINK-SLOW`; with that `w_ms`: leak at most 6%, own energy at least 92% overall and 82% in overlap. A link this slow is outside what the gate handles cleanly; the test guards that the long wait time keeps it usable |
| S12 | S2 through the output queue for 10 simulated minutes, once with the render clock 150 ppm slow and once 150 ppm fast | No underruns, no overruns, at most 1 splice, in both directions |

Reference values. The design model (`python3 docs/plan/reference/gate_sim.py scen`) gave these on
2026-12-17, as the mean of seeds 0 to 2 with the worst seed in brackets. The Rust port uses
another random generator and a 48 kHz signal, so its numbers will differ a little; the limits
above leave room for that. A result far from these values means a porting error, even when it is
inside a limit.

| Scenario | Leak | Own energy, all | Own energy, overlap |
|---|---|---|---|
| S1 | 0.00% [0.00] | 99.9% [99.9] | 99.8% [99.8] |
| S2 | 0.00% [0.00] | 99.4% [99.3] | 98.5% [98.3] |
| S3 | 0.00% [0.00] | 96.7% [95.1] | 91.9% [89.0] |
| S4 | 0.00% [0.00] | 92.6% [91.7] | 82.2% [81.5] |
| S5 | 0.94% [1.19] | 99.1% [98.9] | 97.7% [97.5] |
| S6 | 0.04% [0.13] | 96.8% [95.2] | 91.9% [89.0] |
| S7 | 0.34% [0.38] | 96.7% [95.1] | 91.8% [89.0] |
| S8 | 15.45% [worst seed, the highest: 23.69] | 99.9% | 99.9% |
| S11 | 3.27% [3.85] | 95.9% [94.1] | 89.8% [86.8] |

The model has no noise suppressor delay, so its calibration lag is one frame where the Rust code
measures 0 or 1. S9, S10 and S12 have no model values.

## 4. What every interface task must do

1. Run `pnpm test:e2e`.
2. Open the screenshots in `app/test-results/` with the file viewer and look at each changed
   screen.
3. Compare against `05-app-and-ui-spec.md`: texts, order, states.

An interface task is not done on green tests alone.

## 5. Output formats

File names use `cv_core::util::utc_compact`, for example `cv-solo-20261214-190200.txt`.

### 5.1 Solo report (`cv-solo-<date>-<time>.txt`)

```
Couple Voice solo check                      cv-probe 0.1.0
Date           2026-12-14 19:02 UTC
Microphone     Microphone (fifine Microphone)
Format         1 channel, 48000 Hz, f32
Windows volume 80 %  (-3.5 dB, range -34.5 to 0.0 dB)

Noise floor    raw  n50 -71.2  n90 -69.8  n99 -66.0 dBFS
               det  n50 -88.0  n90 -85.1  n99 -80.4 dBFS
Your voice     raw  p10 -41.0  p50 -29.5  p90 -22.0 dBFS   peak -7.5 dBFS
               det  p10 -42.0  p50 -30.1  p90 -22.4 dBFS
Speech time    7.4 s of 10 s
Clipping       no

Advice
  1. (none)

Result         OK
```

### 5.2 Calibration report (`cv-calibration-<date>-<time>.txt`)

The header as above for this PC, then partner name and microphone, link round-trip time and lag,
then for this PC's microphone: noise, own (normal and loud), bleed (normal and loud), coupling
percentiles and valid frames, separation (worst and typical, det and raw), verdict, thresholds
(`t_noise`, `t_static`, `t_block`, `w_ms`), warnings, and the numbered advice with full text.
A last block repeats the partner's half as received: verdict, separation (worst and typical),
coupling percentiles and lag. Everything in the report comes from `AppState.profile`.

### 5.3 Run report (`cv-run-<date>-<time>.txt`)

Devices, preset and parameters in effect, duration, "Bypass used: yes" or "no", share of time the
gate was open, closed for noise, closed for partner, closed on threshold; number of openings;
time the partner was blocked; link: round-trip time, reports lost, stale events, `late_raises`;
output queue: silent drops and inserts, splices, underruns, overruns; stream restarts; the delay
the mic chain adds, if it was measured. Everything comes from `AppState.session` and
`AppState.chain`.

### 5.4 Diagnostics export (`cv-diagnostics-<date>-<time>.json`)

Top-level keys: `app_version`, `os`, `devices`, `config` (without the identity), `link`,
`partner` (name and microphone name only), `profile`, `chain`, `session`, `engine_counters`,
`queue_counters`, `recent_notices`, `log_tail` (last 200 lines). No audio, no private key, no IP
addresses outside the local network.

## 6. Hardware checks

These are written for the user. Each takes the artifacts of a green CI run. The agent gives the
link to the run page: Actions tab → the run → Artifacts at the bottom.

The files are not code-signed. Windows will show "Windows protected your PC". Choose More info,
then Run anyway.

Results go into `docs/validation/` as a short note per check. Text reports and `.cvtrace` files
can be pasted into the chat or committed to `docs/validation/inbox/`. They contain numbers, device
names and the PC display names, and no audio.

### H0a. Does capture work? (5 minutes per PC, after M2)

You need: both PCs, each with its microphone plugged in.

1. Download the `cv-probe` artifact, unzip it to a folder, for example `C:\cv`.
2. Open that folder, right-click an empty area, choose "Open in Terminal".
3. Run `.\cv-probe.exe devices`. Check that your microphone is in the list.
4. Run `.\cv-probe.exe solo`. If it picks the wrong microphone, add part of the right name:
   `.\cv-probe.exe solo --mic fifine`. Stay quiet when asked, then talk when asked.
5. On the second PC, do the same. For the PC with two microphones, run `solo` once for each.
6. Download the `installer` artifact, run it on one PC, and check that a window titled
   "Couple Voice" opens. Close it.

Send back: every `cv-solo-*.txt` file, and three answers: did the bar move when you talked, was
the microphone name right, did the window open.

Passes when: all microphones are listed by name; each report ends with "Result OK" or with advice
only about volume; noise `n90` raw is under -45 dBFS; the tool did not crash.

### H0b. Measure the room (15 minutes, after M5)

You need: both PCs on the same network, both of you seated as when you play, headphones on,
Discord closed or muted, game sound off.

1. On both PCs run `.\cv-probe.exe pair`. Windows asks about the firewall: allow private
   networks. Both screens show a six-digit number. If they are the same, type `y` on both.
2. On both PCs run `.\cv-probe.exe calibrate`. On one of them press Enter to start. Follow the
   instructions on screen for one minute.
3. For the second microphone on the PC that has two: run step 2 again with `--mic` and part of
   that microphone's name.
4. On both PCs run `.\cv-probe.exe trace --minutes 3` and talk as you would in a game: take
   turns, sometimes talk at the same time, laugh once. Do this once per microphone combination.

Send back: all `cv-calibration-*.txt` and `*.cvtrace` files from both PCs.

Passes when: pairing and calibration finish; lag is 20 ms or less; coupling values are between -40
and -3 dB; both PCs report the same numbers mirrored.

### Gate G1 (after H0b)

The agent reports, per microphone combination, the separation and verdict, and recommends one of:

| Finding | Recommendation |
|---|---|
| Any combination is `poor` | Change the microphone position as advised and repeat H0b before going on |
| All are `excellent` | In the model a plain threshold is enough at this separation. Offer the user the choice: try Discord's own threshold at the advised value first (no virtual cable needed), or continue to H1. Recommended: try the plain threshold for an evening, and continue to H1 either way, because the mic chain also covers the day a microphone is moved |
| Otherwise | Continue to H1 with the presets the traces support |

The user decides.

### H1. The mic chain in a real call (30 minutes, after M7)

You need: VB-CABLE installed on both PCs (download from `https://vb-audio.com/Cable/`, run the
setup as administrator, restart). A friend in a Discord voice channel who can listen for ten
minutes.

1. If a microphone was moved or its volume changed since H0b, run `.\cv-probe.exe calibrate` on
   both PCs again first. It takes a minute.
2. On both PCs run `.\cv-probe.exe run --trace 25`. In Discord on both PCs, set what the tool
   prints under "Discord settings". If a setting has a different name on your screen, write down
   the name you see.
3. Ask your friend to listen. Person A talks for 30 seconds, B stays quiet. Then B talks, A stays
   quiet. Then both talk at once for 15 seconds.
4. Press `b` on both PCs (bypass) and repeat step 3. Press `b` again.
5. On each PC press `l`, say a few words when asked, and note the number it prints.
6. Play for 15 minutes with the tool running. Then press `q`.

Close the Couple Voice window first if it is open: only one copy can run on a PC.

Send back: the `cv-run-*.txt` and `*.cvtrace` files, the two latency numbers, the Discord setting
names that differed, whether the game or its anti-cheat showed any warning, and your friend's
answers:

1. With the tool on, did you hear either person twice or with an echo? When?
2. With bypass, did you hear it?
3. Were any words cut off at the start or end?
4. Did either voice sound robotic or under water?
5. When both talked at once, could you understand both?

Passes when: answer 1 is no and answer 2 is yes; latency is 90 ms or less; the run reports show 0
underruns and 0 overruns; answer 3 is "no" or "rarely".

### Gate G2 (after H1)

The agent reports the result of H1 and recommends one of:

| Finding | Recommendation |
|---|---|
| Pass | Go on: finish the app (M8) and hand over H2 |
| Echo gone but words are cut | Tune presets on the new traces (repeat M6-T7), then repeat H1 |
| Echo still audible | Collect a trace of the failing situation and find the cause. Interface work stops until it is found |
| Dropouts or high latency | Fix in M7, then repeat H1 |

The user decides. Work on the app that was done while waiting for H1 is kept in every case: the
measuring and advice part is useful even if the mic chain needs more work.

### H2. The app (20 minutes, after M8)

1. Install from the `installer` artifact on both PCs. Go through first-run setup.
2. Pair if asked. Run the microphone test from the Calibrate tab.
3. If an advice card offers to raise or lower the input volume: note the volume of your
   microphone in Windows (Settings, System, Sound), press the button, check that the volume
   changed, press Undo and check that it is back. Write down the three numbers. If no card
   offers this, write "no volume advice".
4. Turn on the mic chain. Check Discord still hears you.
5. Close the window. Check the tray icon is there. Open Task Manager and look for
   "WebView2" processes under Couple Voice: there should be none while the window is closed.
   Open the window again from the tray.
6. Unplug the microphone for five seconds and plug it back in. The app should say so and recover.
7. Quit the app on one PC (tray icon, Quit). The other should say that your partner closed the
   app and that the gate is on the plain threshold. Start it again; the two should connect by
   themselves.
8. On one PC turn Wi-Fi off, or pull the network cable, for ten seconds. Both should show
   "Reconnecting…" and then connect again by themselves.
9. Settings → Export diagnostics, on both PCs.

Send back: both diagnostics files and a yes or no for each step, with a sentence on anything
confusing in the interface.

Passes when: every step is a yes (step 3 may be "no volume advice"), and the diagnostics files
show the profile and a connected link.

### H3. Call check and a long session (45 minutes, after M9)

1. Join a voice channel with only the two of you. Run the call check from the app.
2. Play together for 30 minutes with friends, mic chain on, window closed to the tray.
3. During play, note processor and memory use of Couple Voice in Task Manager once.
4. Afterwards export diagnostics on both PCs.
5. On one PC turn on "Start with Windows" in Settings, restart the PC and sign in. Check that the
   tray icon appears without a window and that the two PCs connect again by themselves.

Send back: both diagnostics files, the processor and memory numbers, what the call check showed
in each direction, what your friends said, whether the game or its anti-cheat showed any warning,
and a yes or no for step 5.

Passes when: the call check passes in both directions; underruns, overruns and splices total 2 or
fewer; processor use is under 3% of one core; memory is under 80 MB; friends report no echo; step
5 is a yes.

### Gate G3 (before release)

The user chooses how to publish: unsigned with instructions, or signed. Options are in
`08-release-and-licensing.md`.

## 7. Troubleshooting for the hardware checks

| Symptom | Likely cause | What to try |
|---|---|---|
| `devices` lists nothing | Microphone access is off for desktop apps | Windows Settings → Privacy & security → Microphone → allow desktop apps |
| `pair` finds nobody | Firewall prompt was dismissed, or the PCs are on different networks (guest Wi-Fi) | Run `pair --connect <IP of the other PC>`; allow the app in Windows Firewall for private networks |
| Different numbers on the two PCs | Something is interfering with the connection | Type `n`, try again. If it repeats, stop and report it |
| `run` says the cable is missing | VB-CABLE not installed or PC not restarted | Install, restart, run `devices` and look for "CABLE Input" |
| Friends hear nothing | Discord input device is not "CABLE Output", or the gate threshold is too high | Press `b` for bypass: if they hear you now, report the run file |
| Voice is choppy | Wi-Fi delay | Note it, send the run report; try a network cable |
| "Couple Voice is already running on this PC" | The app, or another `cv-probe` window, is open | Close it (tray icon, Quit) and run the command again |
