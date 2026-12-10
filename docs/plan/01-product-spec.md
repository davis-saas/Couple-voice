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
| FR-13 | Each step can fail with a clear reason and be repeated: too quiet, clipping, the silent person was not silent. |
| FR-14 | Results show, per microphone: noise floor, own level, bleed level, separation, and a verdict in one of four bands. |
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
| FR-31 | A live monitor counts how often the gate blocked the partner and how often own speech was cut, per session. |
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
| NFR-5 | Own speech passed, separation 8 dB or better | Over 98% of speech energy in simulation |
| NFR-6 | Glitch-free running | No audible dropouts in a 30-minute session (H3) |
| NFR-7 | Link loss | The gate falls back within 100 ms. The interface shows it within 1 second |
| NFR-8 | Network traffic | Under 20 kB/s on the local network. Nothing to the internet |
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
