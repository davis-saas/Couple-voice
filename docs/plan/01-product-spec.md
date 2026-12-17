# 01. Product specification

## 1. Users and setup

Two people in one room, 1.5 to 2 metres apart, each at a Windows 11 PC, both wearing headphones,
both in the same Discord voice channel with friends.

| | Person A | Person B |
|---|---|---|
| Microphone | Fifine AM8 (dynamic, cardioid, USB) | Fifine A6V (condenser, cardioid, USB) or a SteelSeries headset microphone |
| Uses today | SteelSeries Sonar | SteelSeries Sonar |

The app is for personal use first and will then be published on GitHub under the MIT licence.

## 2. The problem

There are three ways a voice can be heard twice. The app must tell them apart.

| Path | What happens | Who notices | Fix |
|---|---|---|---|
| A. Mic bleed | A's voice reaches B's microphone through the air and B's microphone sends it to the call | Friends hear A twice. A hears A's own voice back, late | This project |
| B. Double hearing | A hears B in the room and again through the headset | A and B | Mute each other in Discord. The app only explains this |
| C. Headphone leak | Sound from headphones reaches a microphone | Friends hear themselves | Unlikely with closed headphones. The call check reports it if it happens |

Path A is the target.

## 3. Product principles

1. **Small.** One window, few controls. It does one job. It is not a mixer or an equaliser.
2. **Local.** No server, no account, no internet connection, no telemetry.
3. **No audio leaves the PC.** Only loudness numbers go to the partner's PC. This holds during
   calibration too.
4. **Measure, then advise in plain numbers.** Every piece of advice states what was measured and
   what to change.
5. **Fail safe.** If the link to the partner drops, the microphone keeps working with a fixed
   threshold. The app never leaves the user muted without saying so.
6. **Nothing changes without a click.** The app changes a Windows setting only when the user
   presses a button that says what it will do.

## 4. Functional requirements

### Pairing

| ID | Requirement |
|---|---|
| FR-1 | Each copy has a display name. The default is the computer name. |
| FR-2 | Copies on the same network find each other without typing an address. |
| FR-3 | A manual "connect to IP address" field exists for networks where discovery fails. |
| FR-4 | First connection shows the same 6-digit code on both PCs. Both users confirm that the codes match. After that the two copies reconnect on their own. |
| FR-5 | A paired partner can be removed in Settings. |
| FR-6 | Connection state is always visible: not connected, connecting, connected, reconnecting. |

### Advisor

| ID | Requirement |
|---|---|
| FR-10 | The user picks the microphone. The choice is stored by device ID. |
| FR-11 | A solo check works with no partner: noise floor, own voice level, clipping, gain advice. |
| FR-12 | A paired calibration runs five timed steps on both PCs at once: silence, A normal, A loud, B normal, B loud. It takes about one minute. |
| FR-13 | Each step can fail with a clear reason and be repeated: a noise during the quiet step, not enough speech, no level received from the partner, or both people making sound. Distortion and a noisy room are warnings and do not stop the test. |
| FR-14 | Results show, per microphone: noise floor, own level, bleed level, separation (typical, and when the partner is loud), and a verdict in one of four bands. |
| FR-15 | Advice is a short ordered list. Each item states the measurement behind it and the change to make. |
| FR-16 | Advice that the app can apply itself (Windows input volume) has an Apply button and an Undo button. |
| FR-17 | Results are stored as a profile per pair of microphones. Switching microphone loads the matching profile or asks for a new calibration. |
| FR-18 | The app shows the settings to use in Discord as text the user can follow. It does not control Discord. |

### Mic chain

| ID | Requirement |
|---|---|
| FR-20 | The app captures the chosen microphone, processes it and plays the result into a playback device the user chooses. The default is "CABLE Input (VB-Audio Virtual Cable)". |
| FR-21 | If VB-CABLE is missing, the app says so and links to the VB-Audio download page. It does not install it. |
| FR-22 | Processing stages: high-pass filter, noise suppression (on or off), gate, output gain, limiter. |
| FR-23 | The gate is partner-aware while the link is up and calibrated, and falls back to a fixed threshold otherwise. The interface shows which one is active. |
| FR-24 | Three gate presets: Strict (default), Balanced, Relaxed. An Advanced section shows the individual values. |
| FR-25 | Live meters: own level, partner level, gate open or closed, reason when closed. |
| FR-26 | A bypass switch passes the microphone through unprocessed. |
| FR-27 | A latency test reports the delay the chain adds, in milliseconds. |

### Call check and monitor

| ID | Requirement |
|---|---|
| FR-30 | A call check runs with both users alone in a voice channel. It reports whether A's voice comes back out of the call through B's microphone, how loud, and how late. |
| FR-31 | A live monitor shows, per session, how long the gate blocked the partner, how many times it opened, and how many dropouts the audio path had. |
| FR-32 | The app can close to the system tray and keep the mic chain running. |
| FR-33 | Optional start with Windows. |

### Diagnostics

| ID | Requirement |
|---|---|
| FR-40 | Export a diagnostics file: versions, device names and formats, link statistics, calibration numbers, engine counters. It contains no audio. |
| FR-41 | Record a trace of levels for a chosen number of minutes. It contains no audio. |

## 5. Non-functional requirements

| ID | Requirement | Target |
|---|---|---|
| NFR-1 | Delay added by the mic chain | 90 ms or less, measured by the latency test. Expected 60 to 90 ms |
| NFR-2 | Processor use with the window closed, mic chain running | Under 3% of one core |
| NFR-3 | Memory with the window closed | Under 80 MB. The web view is destroyed when the window closes to the tray |
| NFR-4 | Bleed passed while the user is silent, after calibration, wired or good Wi-Fi link | Under 1% of frames in simulation. Confirmed by ear in H1 |
| NFR-5 | Own speech passed, verdict `good` or better | Over 98% of speech energy in simulation |
| NFR-6 | Glitch-free running | No audible dropouts in a 30-minute session (H3) |
| NFR-7 | Link loss | The gate falls back within 100 ms. The interface shows it within 1 second |
| NFR-8 | Network traffic | Under 7 kB/s of UDP payload in each direction on the local network. Measured during planning: about 5.7 kB/s, which is about 17 kB/s for both directions together once IP and UDP headers are counted. Nothing to the internet |
| NFR-9 | Installer size | Under 15 MB |
| NFR-10 | Operating system | Windows 11, x64. Windows 10 version 2004 or later should work but is not tested |

## 6. Out of scope for version 1

- Removing the partner's voice while both talk at once (cancellation). Listed under M11.
- An own virtual audio driver. VB-CABLE is used instead.
- Controlling Discord or any other app.
- Equaliser, compressor, de-esser, voice effects, sound board, sidetone.
- More than two people.
- macOS and Linux builds. The core crates build there, the app does not.
- Sending or recording audio. The only exception is `cv-probe record`, a developer command that
  writes a local WAV file when the user asks for it.
- Push-to-talk and mute hotkeys. Discord already has them.
- Automatic updates. Listed under M11.

## 7. What "done" means for version 0.1.0

1. H0b, H1, H2 and H3 have been run on the user's two PCs and recorded in `docs/validation/`.
2. In a real Discord call, friends confirm they no longer hear either person twice while one
   person talks.
3. A signed or unsigned installer is attached to a GitHub release, with a README that a
   non-developer can follow.

## 8. Where each requirement is specified, built and checked

Short names: `03` is the DSP specification, `04` the network protocol, `05` the app and
interface specification, `07` testing and validation. "Rig" means the two-PC tests in `cv-rig`.
A requirement is met only when its hardware check has passed, where one is named.

| ID | Specified in | Built in | Checked by |
|---|---|---|---|
| FR-1 | `05` 2.3, Setup screen | M5-T4, M8-T5 | Rig; screen test `first-run`; H2 step 1 |
| FR-2 | `04` 3, 4 | M4-T5, M4-T6 | Discovery test (skips without multicast); peer manager dial tests; H0b step 1 |
| FR-3 | `04` 3; `05` Pair screen | M4-T6, M5-T5, M8-T5 | Localhost tests connect by address; `07` section 7 |
| FR-4 | `04` 5.2 | M4-T4, M4-T6 | Pairing test vector; peer manager tests; H0b step 1 |
| FR-5 | `05` 2.3, Pair and Settings screens | M4-T6, M5-T4, M8-T5, M8-T7 | Peer manager test "forget, then pair again" |
| FR-6 | `05` 2.1 (`link`), Home screen | M5-T4, M8-T5 | Screen tests `no-partner`, `reconnecting`; H2 steps 7 and 8 |
| FR-10 | `05` 1.2, 1.3, 2.3; `02` 9 | M5-T1, M5-T4, M8-T5 | Rig; H2 step 1 |
| FR-11 | `03` 3.2, 3.3, 6; `05` 1.7 | M1-T8, M2-T5, M5-T4 | `cv-probe solo` test; rig solo check; H0a |
| FR-12 | `03` 3; `04` 5.3; `05` 1.5 | M3-T2, M3-T3, M5-T3, M5-T4, M8-T6 | Orchestrator tests; rig calibration; H0b |
| FR-13 | `03` 3.2 to 3.4; `05` 1.5 | M1-T8, M3-T2, M5-T3, M8-T6 | Orchestrator failure cases; screen test `cal-step-failed` |
| FR-14 | `03` 3.6 to 3.8; `05` Results screen | M3-T3, M8-T6 | Verdict boundary tests; screen tests `results-*`; H0b |
| FR-15 | `03` 6; `05` 6 | M1-T8, M3-T4 | One test per rule; text test |
| FR-16 | `05` 1.6 | M2-T4, M8-T1, M8-T6 | Rig apply and undo; H2 step 3 |
| FR-17 | `03` 3.8; `05` 1.4 | M3-T3, M5-T1, M5-T4 | Profile store tests; rig restart test |
| FR-18 | `05` 6 (`A-DISCORD-CHAIN`, `A-MUTE-EACH-OTHER`, `A-PLAIN-THRESHOLD`) | M3-T4, M7-T5, M8-T7 | Text test; H1 step 2 |
| FR-20 | `02` 6; `05` 1.1 | M7-T1, M7-T2, M7-T3 | Rig mic chain tests; H1 |
| FR-21 | `05` 1.1, 2.5, Mic chain screen | M7-T3, M7-T5, M8-T7 | Rig; screen test `chain-cable-missing` |
| FR-22 | `03` 2, 4.3, 4.4 | M1-T2, M1-T3, M6-T2, M6-T3 | Unit tests; no-allocation tests |
| FR-23 | `03` 4.1, 4.2; `05` 1.4 | M3-T1, M6-T1, M6-T3, M7-T3 | Gate vectors; scenarios S8 and S9; rig link-cut test |
| FR-24 | `03` 4.5; `05` 1.4 | M1-T1, M5-T1, M7-T3, M8-T7 | Preset mapping test; rig preset test |
| FR-25 | `03` 4.7; `05` 2.4 | M1-T5, M5-T4, M8-T4 | Rig meters test; component tests |
| FR-26 | `03` 4.4; `05` 2.3 | M6-T3, M7-T3 | Engine bypass test; rig bypass test; H1 step 4 |
| FR-27 | `03` 8; `05` 1.9 | M7-T4, M7-T5 | Latency tests; H1 step 5 |
| FR-30 | `03` 7; `04` 5.4; `05` 1.8 | M9-T1, M9-T2 | Analysis tests; rig call check; H3 step 1 |
| FR-31 | `05` 2.1 (`session`), Home screen | M7-T3, M8-T5 | Rig `blocked_partner_s` test; H3 |
| FR-32 | `05` 3 | M8-T3, M9-T3 | H2 step 5; H3 step 2 |
| FR-33 | `05` 3 | M9-T3 | H3 step 5 |
| FR-40 | `07` 5.4 | M8-T8 | Rig diagnostics test; H2 step 9 |
| FR-41 | `03` 9; `05` 1.9 | M1-T6, M5-T4, M5-T5, M8-T8 | Trace round-trip tests; H0b step 4 |
| NFR-1 | `03` 8; decision D21 | M7-T4 | Rig latency test; H1 step 5 |
| NFR-2, NFR-3 | `05` 3; decision D19 | M8-T3, M9-T3 | H3 step 3 |
| NFR-4, NFR-5 | `03` 4; `07` 3 | M6-T6 | Scenarios S1 to S7; H1 by ear |
| NFR-6 | `03` 5 | M6-T4, M7-T2 | Output queue tests; scenario S12; H3 |
| NFR-7 | `03` 4.1; `04` 7 | M3-T1, M7-T3 | Envelope test; scenario S9; rig link-cut test |
| NFR-8 | `04` 6 | M4-T3 | Byte-rate test |
| NFR-9 | `08` 7 | M10-T3 | Release workflow size check |
| NFR-10 | `02` 11 | M0-T4 | CI `windows` job; H0a to H3 on Windows 11 |
