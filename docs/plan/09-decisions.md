# 09. Decisions and open questions

Add an entry whenever a specification changes, a dependency is added, or a threshold moves. Never
edit an old entry; add a new one that replaces it and say which.

Entry format:

```
### D<n>. <title>  (date, task ID)
Decision: …
Why: …
Rejected: …
Replaces: D<m>   (if any)
```

## Decisions made during planning (2026-12-10)

### D1. Tauri 2 with a React interface
Decision: Rust core, web interface in a Tauri 2 window.
Why: small installer; the interface can be developed and screenshot-tested in an ordinary browser
with a mock back end, which is the only way a cloud agent can see it.
Rejected: a native Rust toolkit (cannot be checked visually without a display); Electron (size).

### D2. Logic in plain crates, devices at the edge
Decision: `cv-core`, `cv-sim`, `cv-net`, `cv-app` have no device access and take time as a
parameter.
Why: agents work on Linux without sound hardware. This makes nearly every task verifiable there.

### D3. `cpal` for audio, the `windows` crate for input volume
Decision: `cpal` 0.18.2 for capture, render and loopback; direct `IAudioEndpointVolume` calls for
volume.
Why: `cpal` is maintained, callback-based and enough. `wasapi` 0.28 does not wrap endpoint volume
either, so it would not remove the direct calls.
Rejected: `wasapi` crate for everything (lower level, more code that cannot be run here). It
remains the route to per-process loopback (M11).

### D4. QUIC for the link
Decision: `quinn` with self-signed certificates on both sides.
Why: one library gives encryption, a reliable stream, unreliable datagrams, keep-alive and loss
detection. The pattern is verified (appendix A2).
Rejected: plain UDP plus TCP (no authentication); the Noise protocol by hand (more code to get
wrong).

### D5. Pairing by compared code with a commitment
Decision: the commit, nonce, reveal exchange of the protocol document, six digits.
Why: a plain hash of both fingerprints can be forced to collide by a device in the middle that
tries many keys. The commitment removes that.
Rejected: typing a code (works too, more effort for the user); trusting the first connection
silently.

### D6. No audio leaves the PC, including during calibration
Decision: only level numbers and statistics cross the network.
Why: each PC can compute everything it needs from its own microphone and the partner's reported
levels. Simpler and private.
Replaces: the statement in `PLAN.md` that short audio snippets are exchanged during calibration.

### D7. The detector always uses RNNoise output
Decision: gate decisions, calibration and reports use the level after RNNoise, whether or not
noise suppression is applied to the audio.
Why: one level domain everywhere. Keyboard and fan noise count less. The cost is 45 µs per frame.

### D8. Separation is measured against the hold-aware own level
Decision: `sep_worst = own.peak_p10 - bleed.loud.p95`, where `peak_p10` uses a 200 ms running
maximum.
Why: the simulation showed the 10th percentile of single frames is far too pessimistic. A gate
with a 200 ms hold only needs speech to reach the threshold once per 200 ms.

### D9. Gate defaults
Decision: the values in the DSP specification section 4.5; Strict is the default preset.
Why: in simulation Strict passed at most 0.05% of bleed-only frames from -35 to -5 dB coupling,
and the user's complaint is the echo. Balanced and Relaxed trade a little leak for fewer cut-outs during overlap.

### D10. Short hold while the partner talks
Decision: 40 ms hold and 30 ms release when the partner is active, 200 ms and 80 ms otherwise.
Why: simulation at -12 dB coupling. Of the bleed that arrives while the user is not speaking, a
200 ms hold still lets through an amount only 9.5 dB below the total; a 40 ms hold lowers that to
16.6 dB below, at the cost of 4 points of own-speech energy during overlap (95.6% to 91.7%).

### D11. Verdict bands at 18, 8 and -3 dB
Decision: as in the DSP specification section 3.7.
Why: simulation. A static gate still passed 4% of bleed-only frames at 18.7 dB separation. The
partner-aware gate kept 92% of all own-speech energy at -3.3 dB and 82% at -6.3 dB.
Replaces: the 15 and 6 dB guesses in `PLAN.md`.
Revisit: after H0b with real traces.

### D12. Clock drift handled by dropping or inserting silent frames
Decision: the output queue of the DSP specification section 5.
Why: a gate produces true silence many times a minute, and changing the length of silence is
inaudible. No resampler in the live path, no pitch change, simple to test.
Rejected: adaptive resampling with a control loop (used by Vox; more parts); discarding backlog
(AudioManager; audible).

### D13. Processing runs in the capture callback
Decision: no separate DSP thread in version 1.
Why: the whole frame costs well under 0.2 ms. Fewer threads and queues.
Revisit: if DeepFilterNet is added (M11).

### D14. Levels are normalised to the volume at calibration time
Decision: DSP specification section 2.4.
Why: a change of the Windows input volume, including one the app makes from advice, would
otherwise invalidate the profile on both PCs.

### D15. Engine and headless tool before the window
Decision: milestone order M5 → M6 → M7 → M8.
Why: the riskiest question is whether the gate removes the echo in the real room. `cv-probe run`
answers it weeks earlier than a finished interface would.
Replaces: the phase order in `PLAN.md` (Advisor app before mic chain).

### D16. Advice text is produced in Rust
Decision: `cv_core::advice::render`.
Why: `cv-probe` and the app must say the same thing.

### D17. JSON for control messages, fixed binary for level reports
Why: control messages are rare and benefit from being readable and tolerant of new fields.
Reports are frequent and fixed.

### D18. `ring` as the TLS provider
Decision: keep `ring` and allow the deprecation warning at the one call site.
Why: the alternative provider needs CMake and NASM on Windows. Post-quantum key exchange is not
relevant for a pinned link inside a home network.

### D19. The window is destroyed while in the tray
Why: the WebView2 processes are most of the memory. The mic chain does not need them.

### D20. VB-CABLE is required for the mic chain and never bundled
Why: writing and signing an audio driver is out of reach. VB-Audio's terms allow linking, not
silent bundling.

### D21. Delay target is 90 ms
Decision: NFR-1.
Why: capture period, RNNoise (10 ms), wait time (20 ms), output queue (about 20 ms), render buffer
and the cable add up to 60 to 90 ms.
Replaces: "under about 50 ms" in `PLAN.md`.

### D22. One clock for the whole process
Decision: `cv_core::clock::Clock`. The audio backend stamps frames, the peer manager stamps report
arrivals and the controller times its steps, all with the same clock object.
Why: the partner envelope compares frame times with report arrival times. Two clocks, or a
simulated sound card beside a real network, would make reports look early or late by arbitrary
amounts.
Refines: D2.

### D23. Tests run on virtual time unless a real link is part of the test
Decision: the rules in `07-testing-and-validation.md` section 2. Guided flows (calibration, call
check) are state machines without I/O, tested with a hand-moved clock. A test over a real
localhost link runs the simulated sound card at real-time pace and asserts bounds.
Why: a fast simulated sound card with a real link makes reports look seconds late. Exact
assertions on real time are flaky.
Rejected: a simulated network inside `cv-net` (the real QUIC path would go untested); everything
at real-time pace (slow).

### D24. The controller is built in three parts and tested on a two-PC rig
Decision: tasks M5-T4, M7-T3 and M8-T1, and the test crate `cv-rig` (a simulated sound card, a
modelled room, two controllers, virtual users). From M5 on, `cv-probe` drives the controller and
has no logic of its own.
Why: the hardware checks H0b and H1 then exercise the code the app will use, and the controller
is tested end to end on Linux long before a window exists.
Rejected: one controller task in M8 (too large for one session, and H0b and H1 would test
throw-away command-line code); two `cv-probe` processes with simulated audio (their signals
would be unrelated, so there would be no bleed to measure).

### D25. Solo analysis is part of the first milestone
Decision: task M1-T8 holds the silence and talker statistics and the four gain and noise rules.
Why: the first hardware check, H0a, already prints them.

### D26. The identity file stores hexadecimal text
Why: it avoids a `base64` dependency for two short fields.

### D27. The design model's gate decisions are a test vector
Decision: `reference/gate_vector.json`, written by `gate_sim.py export`. The Rust gate must
reproduce both of its state sequences frame by frame (M6-T1).
Why: it guards the translation from pseudo-code to Rust with a long, realistic sequence. The
short hand-made vectors cannot cover every interaction of hold, hysteresis and partner state.

### D28. Work continues while the user runs a hardware check
Decision: every STOP task lists what may be done meanwhile. Work on the app (M8) may go on while
H1 is open; gate G2 decides only whether it continues unchanged.
Why: a check can take the user days. The measuring and advice part of the app is needed
whatever H1 shows.

### D29. Partner reports are used as they arrive
Decision: no correction for the user's own voice inside the partner's reports.
Why: tried in the planning simulation (appendix B). It helps only when coupling is about -8 dB or
stronger, the passed speech energy barely changes, and it adds a rule and a parameter.
Revisit: M11, if H0b shows coupling that strong after the user followed the placement advice.

## Open questions

Each has a default so work is never blocked.

| # | Question | Default until answered | Answered by |
|---|---|---|---|
| Q1 | What are the real coupling and separation for the AM8, the A6V and the headset microphone? | Simulation values | H0b |
| Q2 | Is the spread between typical and worst coupling in a real room close to the simulated 5 dB? | Yes | H0b traces |
| Q3 | Does RNNoise lower distant, reverberant speech more than close speech? That would help separation | Assume no effect | H0b: compare raw and detector separation |
| Q4 | Is the Windows volume in dB accurate for these microphones? | Trust it; suggest recalibration beyond 6 dB | H2 step 3 |
| Q5 | How much delay does VB-CABLE itself add? | About 20 ms | H1 latency test |
| Q6 | Exact names of Discord's voice settings | As written in the advice text | H1 step 2 |
| Q7 | Do games with anti-cheat object to virtual audio devices? | No known problem with VB-CABLE | H1 and H3 |
| Q8 | Does Wi-Fi between the two PCs keep lag at or under 20 ms? | Yes | H0b |
| Q9 | Does TypeScript 7 work with the lint and test tools? | Use what the Vite template installs | M0-T2 |
| Q10 | Do the WebView2 processes really exit when the window is destroyed? | Yes | H2 step 5 |
| Q11 | The exact `targets` setting of cargo-deny 0.22, and the current major versions of the GitHub actions | Read their documentation on the day | M0-T1, M0-T4 |
| Q12 | Do the real-time tests hold their bounds on a busy CI machine, and does `check.sh` stay under 15 minutes? | Yes | The first CI runs of M5-T2 and M5-T4 |
