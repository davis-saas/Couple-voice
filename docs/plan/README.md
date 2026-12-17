# Couple Voice: implementation plan

This folder is the build plan for Couple Voice. It is written so that a coding agent with no
earlier context can pick up the next task and finish it.

`PLAN.md` in the repository root is the background: the problem, the research and why this design
was chosen. Where `PLAN.md` and this folder disagree, this folder wins.

## What is being built

A small Windows app for two people who play games in the same room on two PCs. Each PC runs the
app. The two copies find each other on the home network and tell each other, a hundred times a
second, how loud their own microphone is. No audio leaves either PC. With that information the app
does two things:

1. **Advisor.** A guided one-minute test measures how much of each voice reaches the other
   microphone and says exactly what to change.
2. **Mic chain.** The app sits between the microphone and Discord and opens the microphone only
   when the sound is louder than the partner's voice could explain.

## Reading order

| File | Read it when |
|---|---|
| `../../AGENTS.md` | Always, first. Ground rules and commands. |
| `STATUS.md` | Always, second. Shows which task is next. |
| `06-milestones.md` | To get the task you are about to do. |
| `01-product-spec.md` | Once. What the product must do, and what it must not do. |
| `02-architecture.md` | Once, then as a reference. Crates, threads, dependencies, file layout. |
| `03-dsp-spec.md` | Before any task in `cv-core`, `cv-sim` or the engine. All formulas and constants. |
| `04-network-protocol.md` | Before any task in `cv-net`. Discovery, pairing, message formats. |
| `05-app-and-ui-spec.md` | Before any task in `cv-app` or `app/`. State model, commands, screens, text. |
| `07-testing-and-validation.md` | Before writing tests, and before asking the user to test on hardware. |
| `08-release-and-licensing.md` | For milestone M10 and whenever a dependency is added. |
| `09-decisions.md` | When a spec looks wrong or a choice looks odd. Add to it when you change a decision. |
| `appendix-a-verified-snippets.md` | Before calling `cpal`, `rubato`, `nnnoiseless`, `quinn`, `rustls`, `rcgen` or `mdns-sd`. |
| `appendix-b-simulation.md` | Before touching gate constants or simulation thresholds. |
| `reference/gate_sim.py`, `reference/gate_vector.json` | The design model behind appendix B, and 6000 gate decisions from it that the Rust gate must reproduce (task M6-T1). |

## Milestones at a glance

The order is risk first: measure on the real hardware early, prove the gate fixes the echo in a
real call, and only then build the full interface.

| ID | Milestone | Ends with |
|---|---|---|
| M0 | Repository scaffold, CI, empty app that builds on Windows | Installer and `cv-probe.exe` download from CI |
| M1 | `cv-core` foundations: levels, filters, statistics, noise suppression wrapper, level reports, trace files, solo analysis | Tests green |
| M2 | `cv-audio` capture, test backends, and `cv-probe devices` / `solo` | **H0a**: user runs a 5-minute check on both PCs |
| M3 | Calibration analysis, advice rules, simulation model of two PCs in one room | Tests green |
| M4 | `cv-net`: identity, discovery, pairing, transport, peer manager | Two-instance tests green on Linux |
| M5 | Controller part 1, the two-PC test rig, `cv-probe pair` and `calibrate` | **H0b**: user measures the real room. Decision gate **G1** |
| M6 | Engine core: gate, gain stage, output queue, trace replay | Simulation acceptance green |
| M7 | Playback, controller part 2 (mic chain), latency test, `cv-probe run` | **H1**: mic chain without a window in a real Discord call. Gate **G2** |
| M8 | Controller part 3, Tauri shell, all screens, diagnostics | **H2**: user runs the real app |
| M9 | Call check, tray menu, start with Windows | **H3**: call check and a 30-minute session |
| M10 | Release: installer, documents, licences, v0.1.0 | Gate **G3**, public release |
| M11 | Optional and research items | No fixed end |

`H` items are hardware checks only the user can do. `G` items are decisions the user makes from the
results. Both are described in `07-testing-and-validation.md`.

## What an agent can and cannot verify

Agents normally run in a Linux container with no sound devices and no Windows. The design accounts
for that:

- All signal processing, analysis, protocol and app logic lives in crates that build and test on
  Linux. Most tasks can be finished and fully verified there.
- Windows-only code is kept thin. It is type-checked from Linux with
  `cargo check --target x86_64-pc-windows-msvc` and built for real by the CI job on a Windows
  runner.
- Nothing can prove that audio works on the user's PCs except the user running it. Tasks that
  need that end in an `H` check. Until the user reports the result, the task is "built, not
  validated", and `STATUS.md` must say so.

## Words used in this plan

| Word | Meaning |
|---|---|
| Bleed | The partner's voice arriving at your microphone through the air. |
| Own level | The level of your own voice at your own microphone. |
| Coupling | Bleed level at the listener's microphone minus the talker's level at the talker's own microphone, in dB. Always negative in a workable setup. |
| Separation | Own level minus bleed level at the same microphone, in dB. Bigger is better. Two versions are used: typical (your normal voice against your partner's normal voice) and worst case (your quieter words against your partner's loudest moments). |
| Detector level | The level used for all decisions: 10 ms RMS of the microphone signal after the high-pass filter and RNNoise. |
| Raw level | 10 ms RMS after the high-pass filter only. Used for gain advice and for advice about Discord's own settings. |
| Level report | The 18-byte message one PC sends the other every 10 ms. |
| Partner envelope (E) | The recent maximum of the partner's reported detector level, held and then released slowly. |
| Static gate | A gate with one fixed threshold. |
| Partner-aware gate | The gate in this project: the threshold follows the partner envelope. |
| Wait time (W) | How long the engine delays the microphone signal so that the partner's reports can arrive before a decision. |
| Profile | The stored result of one calibration for one pair of microphones. |
| Trace | A file of per-frame levels and received reports. It contains no audio. |
| Mic chain | Capture, process, and play into a virtual cable that Discord uses as its microphone. |
| VB-CABLE | A free virtual audio cable from VB-Audio. The user installs it separately. |
| Controller | The one task in `cv-app` that owns all app state. The window and `cv-probe` both drive it. |
| Rig | The test crate `cv-rig`: two controllers, a simulated sound card and a modelled room in one process. |
| Virtual time | Time from a clock that tests move by hand, so a one-minute calibration runs in milliseconds. |
