# Couple Voice: investigation and plan

Nothing is built yet. This is what I found, how the tool could work, and the order I would build it in.

This document is the background. The task-by-task build plan is in [`docs/plan/`](docs/plan/README.md). Where the two differ, `docs/plan/` is right; the differences are recorded in [`docs/plan/09-decisions.md`](docs/plan/09-decisions.md) as D6, D11, D15 and D21.

## Short version

- The idea is sound, and I found no consumer tool that does it. Every existing mic tool works on one PC alone. None measures how much of your voice lands in your partner's mic, and none lets the two mics know about each other.
- Build it in three levels, and stop as soon as the problem is gone:
  1. **Advisor** (what you described). Both PCs connect over the home network, you each talk for a few seconds, and the app tells you exactly what to change. It installs no driver and does not touch your audio.
  2. **Partner-aware gate** (the Sonar replacement). The app sits between your mic and Discord and mutes your mic whenever the sound in it is your partner and not you. It knows that because the other PC tells it, live.
  3. **Cancellation** (only if level 2 is not enough). The app subtracts your partner's voice from your mic. This is the hard one.
- Before writing any app, spend one evening recording both mics during a normal session and measuring the numbers. That tells us whether level 1 alone will fix it for you.

## Your setup

| | |
|---|---|
| PCs | Both Windows 11 |
| Your mic | Fifine AM8 (dynamic, cardioid) |
| Her mic | Fifine A6V (condenser, cardioid) or a SteelSeries headset mic |
| Listening | Headphones, both of you |
| Distance | 1.5 to 2 m apart |
| Voice app | Discord |
| Goal | A standalone app for the two of you first, then open source on GitHub |

What this means for the plan:

- **The likely main direction is your voice into her A6V.** Condensers are usually used further from the mouth with the gain turned up. The mic's sensitivity is not the problem in itself, since it raises her voice and the bleed equally. Your AM8 is a dynamic mic meant to be used close, so her voice into your mic is probably the smaller problem. Phase 0 will confirm or correct both.
- **Her headset mic is a ready-made comparison.** It sits a few centimetres from her mouth, which gives about 30 to 36 dB of separation in theory. If the echo disappears when she uses it, the A6V's position and gain are the cause.
- **Both desk mics are directional.** A cardioid mic is least sensitive at its back, so pointing the back of each mic at the other person is free separation. Rooms reflect sound, so expect a modest gain, not a cure.
- **Mic distance is the biggest lever for the desk mics.** They can sit anywhere from 5 to 40 cm from the mouth, and that distance sets the separation (numbers below).
- **Headphones on both sides make headphone leak (path C below) unlikely.** It stays in the tool as a quick check, not a focus.
- **She switches mics, so the app keeps one calibration per mic** and picks it by whichever mic is selected.
- **Windows 11 on both PCs** means the app can listen to Discord alone for the call check.
- **Open source** rules out shipping our own driver and points to the free VB-CABLE as a separate install.
- **Standalone app.** I read "dedicated app" as its own small program, not something tied to Discord. Level 2 hands over a normal virtual mic, so it works with Discord, in-game chat, or anything else.

## The problem, precisely

"Echo" in a shared room comes from three different paths. They need different fixes, so the tool has to tell them apart.

| Path | What happens | Who hears it | Fix |
|---|---|---|---|
| **A. Mic bleed** | Your voice crosses the room into her mic and gets sent to the call. | Friends hear you twice. You hear yourself back in your headphones, late. | Gate, gain, mic position. This is the one you described. |
| **B. Double hearing** | You hear her across the room, then again through your headset. | Only the two of you. | Mute each other inside Discord. No mic setting fixes this. |
| **C. Headphone leak** | Sound from her headphones leaks into her mic. | Friends hear themselves. | Lower volume, closed-back headphones, echo cancellation. |

The tool can separate these by timing. Bleed across a room arrives almost instantly (sound covers 2 m in about 6 ms). Anything that comes back through the call arrives a network round trip later.

### Why a gate usually works, and when it stops working

Your mouth is much closer to your mic than hers is, so you are much louder in it. Sound drops about 6 dB each time the distance doubles:

- Mic 10 cm from your mouth, partner 1.5 to 2 m away: about 24 to 26 dB of separation in theory.
- Mic 30 cm from your mouth, same room: about 14 to 16 dB.

Real rooms reflect sound, so expect less than that. A gate set between the two levels passes you and blocks her. It stops working when:

- Automatic gain or automatic sensitivity is on. Both turn the quiet bleed up or the threshold down while you are silent.
- The mic is far from your mouth or the gain is high.
- She laughs or shouts. The bleed jumps over a fixed threshold.

That last case is why a fixed gate "sometimes" fails, and it is what the partner-aware gate fixes.

## What you can try before any app

These cost nothing, and they are what the advisor would tell you first. Change one at a time so you can tell what helped.

1. **Compare her two mics.** Play one session with her headset mic and one with the A6V. If the echo only shows up with the A6V, the fastest fix is the headset mic whenever you play together, and the steps below are about making the A6V usable too.
2. **Aim the desk mics.** Turn each one so its back faces the other person.
3. **Bring each desk mic to about 10 cm from the mouth, then turn its gain knob down** until the voice sits at a normal level in Discord.
4. **In Discord, turn off automatic input sensitivity and automatic gain control.** Then set the sensitivity slider by hand, just above where the other person's voice lights it up while you stay silent.
5. **If the complaint is hearing each other twice,** mute each other in Discord. Your friends still hear you both.

## What exists today

| Tool | What it offers | Why it does not solve this |
|---|---|---|
| SteelSeries Sonar | AI noise cancelling in three strengths, noise gate, compressor, 10-band EQ | One PC at a time. Does not tell you where to set the gate. Heavy. |
| Discord built-in | Input sensitivity (a gate), Krisp noise suppression, echo cancellation, automatic gain | Krisp is built to remove non-voice noise, and users report it leaves nearby talking in. The automatic options can make bleed worse. |
| Krisp app | Background voice cancellation that removes other people in the room | Subscription, and one more app in the chain. Krisp's own partner material says voices of similar loudness are the hard case. |
| NVIDIA Broadcast | Noise removal and room echo removal | Needs an RTX card. Nothing in NVIDIA's documentation says it removes other voices. |
| Equalizer APO with plugins | Free system-wide gate or noise suppression on the mic | Fiddly to set up, no guidance, one PC at a time. |
| Dugan automixers, Auphonic crossgate | Mics that know about each other and share or cross-gate | The right idea, but they are conference hardware and podcast post-production, not something for two gaming PCs. |

The pro-audio world already solved this for conference tables and podcasts: the mics share their levels, and whichever mic is not the loudest gets turned down. We would bring that technique to two gaming PCs on a home network.

## How it would work

### Level 1: Advisor

Both people open the app. The apps find each other on the home network and show a short code to confirm the pairing. Then a guided test runs for about a minute:

1. **Silence, 5 seconds.** Measures the background noise in each mic.
2. **You talk, she stays quiet.** Read a line normally, then loudly. Measures how loud you are in your mic and how much of you lands in hers.
3. **She talks, you stay quiet.** The same, reversed.
4. **Call check (optional).** With both of you in a Discord call, you talk and the app listens to what Discord plays in your headphones. If your own voice comes back, the echo is still getting through after Discord's processing. This is the pass or fail test for the whole setup.
5. **Leak check (optional).** Plays a tone in the headphones and listens for it in the mic.

The result is saved per mic, so her A6V and her headset mic each get their own numbers and advice.

For each mic the app then knows three numbers: your voice level, the bleed level, and the noise floor. The gap between the first two is the **separation**, and it decides the advice:

| Separation | Verdict | Advice |
|---|---|---|
| 15 dB or more | A plain gate will do | Exact gate threshold, halfway between the two levels |
| 6 to 15 dB | Tight | Threshold, plus position and gain changes, plus the partner-aware gate |
| Under 6 dB | A gate cannot separate you | Move or change the mic, or use push-to-talk |

These bands are my starting guesses and need tuning against real recordings. Update: a simulation run for the detailed plan replaced them. The verdict now uses two numbers: a plain threshold is enough when your quieter words stay 10 dB above your partner's loudest moments, and otherwise the smart gate is rated by how far your normal voice is above your partner's normal voice (12 dB or more is clean, 2 to 12 dB works with some cut-outs when you both talk). See [`docs/plan/appendix-b-simulation.md`](docs/plan/appendix-b-simulation.md).

What the app would suggest, depending on what it measured:

- **A gate threshold in dB**, shown as the value to type into Discord's input sensitivity or Sonar's noise gate.
- **Turn off automatic sensitivity and automatic gain** in Discord when bleed is being amplified.
- **Lower the Windows mic level** to a specific value. The app can apply this one itself.
- **Move the mic closer.** Halving the distance to your mouth buys about 6 dB.
- **Turn the mic's dead side toward your partner** if it is a directional mic.
- **Mute each other in Discord** when path B is the complaint.
- **Lower headphone volume or use closed-back headphones** when path C shows up.
- **Re-test.** Every change is followed by a 10-second re-check that shows whether the number moved.

### Level 2: Partner-aware gate

This is the "mic settings like Sonar, but for couples" part. The app takes your real mic, processes it, and hands Discord a clean virtual mic. The chain is deliberately short:

1. Input gain
2. Noise suppression (on or off, one strength slider)
3. Gate

The gate is the couples feature. Each PC sends the other its current mic loudness about 100 times a second. Calibration already measured how much of her voice reaches your mic. So your gate opens only when your mic is louder than her voice alone could explain. When she shouts, your threshold rises with her and falls back afterwards.

Details that matter:

- **Short delay on purpose.** Her level report can arrive a few milliseconds after her voice reaches your mic, so the app holds your mic back by 10 to 20 ms to decide first. Target: 90 ms or less added in total. (The first estimate of 50 ms left out the noise suppressor and the virtual cable.)
- **Fail-safe.** If the link to the other PC drops, the gate falls back to the fixed threshold from calibration. Your mic never gets stuck muted.
- **Only loudness numbers cross the network**, during the calibration test as well as during play. No audio leaves either PC. (An earlier version of this plan exchanged short audio snippets during calibration. That turned out to be unnecessary.)
- **Discord's own processing goes off** (noise suppression, automatic gain, automatic sensitivity) so the two do not fight.

### Level 3: Cancellation

Two routes, both research-grade for this use:

- **Subtract using her mic as reference.** The same maths echo cancellers use, with her mic signal streamed to your PC. The hard parts: two sound cards never run at exactly the same speed, and her voice changes on its way across the room.
- **AI voice isolation.** A model that knows your voice and removes everyone else. Research models exist (Personalized PercepNet, personalized DeepFilterNet2, Look Once to Hear), but I found only one with confirmed public code, and none packaged for this.

I would not plan this in detail until level 2 has been tried on your setup.

## Technical building blocks

**App framework: Tauri 2 (Rust core, small web UI).** It gives a small installer and low memory use, which is the point of leaving Sonar. The Rust libraries we need exist:

| Need | Library | Notes |
|---|---|---|
| Mic capture and playback | `cpal` | Uses the standard Windows audio system |
| Finding the other PC | `mdns-sd` | Automatic discovery on the home network. Its docs still call it beta. |
| Noise suppression, light | `nnnoiseless` | Pure-Rust port of RNNoise |
| Noise suppression, stronger | DeepFilterNet | MIT or Apache licence including the model, runs in real time on a laptop CPU, at least 20 ms latency. No longer maintained. |
| Echo-canceller maths for level 3 | `aec3` | Pure-Rust port of the WebRTC echo canceller |
| Sample-rate conversion | `rubato` | Needed when the mic and the virtual cable run at different rates |

A C#/.NET app would be quicker to prototype on Windows, but heavier to ship. I would only go that way if you have someone who prefers C#.

**Connecting the two PCs.** No cloud server is needed. Each app announces itself on the home network, and they talk directly. A manual "enter the other PC's address" box covers networks that block discovery. Windows will show its firewall prompt on first run.

**Why not a web page.** Browsers only allow mic access on secure pages or on the PC itself, so one PC cannot serve the page to the other over the home network. A web page also cannot act as a microphone for Discord. It has to be a small app on both PCs.

**Getting processed audio into Discord (level 2 only).** Windows has no built-in virtual microphone, so there are three options:

| Option | How | Trade-off |
|---|---|---|
| **VB-CABLE** (the choice for this project) | The app plays the cleaned mic into the cable, Discord uses the cable as its mic | A separate free driver you each install once. The open-source repo links to it and does not bundle it. |
| Our own virtual mic driver | Build on Microsoft's sample driver | Out of scope. Publishing a driver needs a paid EV code-signing certificate and Microsoft's hardware program. The open-source Virtual Audio Driver project could replace VB-CABLE later, but it is still beta and needs Windows test mode. |
| System effect on the mic (the Equalizer APO approach) | No virtual device at all | Reports of app-specific problems, and our gate would need live network data inside the Windows audio service. Unproven. |

**Applying settings automatically.**

- The Windows mic level can be set by the app.
- Discord does have a way for apps to change voice settings, but it is a closed beta that is not accepting new developers. Plan on showing the exact numbers to type in.
- Sonar has no official way for other apps to change its settings.

**Listening to what Discord plays (the call check).** Windows can capture the audio of one app only. Microsoft documents this from build 20348, so it works on both your Windows 11 PCs. Windows 10 users of the open-source release would get a fallback: the app captures all PC sound and asks them to pause the game during the check.

## Existing open-source projects to build on

There is no project worth forking as the base, but several are worth borrowing from. None of them links two PCs, measures bleed, or gives advice.

I read the code and commit history of each one (as of 9 December 2026). Nothing was built or run: they are Windows programs, and I do not execute downloaded code.

| Project | Activity | Code quality | Use it for |
|---|---|---|---|
| [sonero](https://github.com/Tatsu21/sonero) (C++ and Qt, MIT) | The most active: 61 commits from July to 30 November 2026, 30 of them in the last 90 days | High. The gate is a proper expander with attack, hold, release and hysteresis. Each processing stage has tests, and the automated builds test Linux and Windows. | The gate design and the order of the mic chain, ported to Rust |
| [Vox](https://github.com/samsam07/Vox) (Rust, MIT) | 38 commits: a burst in June 2026, six more in November, the last on 28 November | High. Built milestone by milestone with design docs, a changelog and 68 tests. It measures network jitter and corrects clock drift. | The network link, and its clock-drift handling |
| [AudioManager](https://github.com/Sdomit/AudioManager) (Rust and Tauri 2, Apache 2.0) | 217 commits from 25 May to 22 July 2026, nothing since | Mixed. The audio callbacks avoid locks and memory allocation, and settings reach the audio thread safely. But it handles clock drift by throwing audio away, a dead audio stream is not restarted, and some comments claim more than the code does. | Its gain-sharing automixer, its gate, and the way settings reach the audio thread. Check each piece before copying. |
| [noisegate](https://github.com/yashsomalkar/noisegate) (Rust, MIT or Apache) | All 15 commits were made in under two hours on 25 April 2026, nothing since | A clean design with good comments, but it never ran properly: the last commits chase a capture stall. No tests, and no gate despite the name. | Reading only, as a sketch of a Windows audio engine |
| [crispy](https://github.com/sleep3r/crispy) (Rust and Tauri 2, MIT) | 153 of 157 commits in January and February 2026, the last on 1 September | Weak on the live audio path. It takes a lock and allocates memory for every audio sample, has no drift handling, and its README describes features the live path does not have. | Nothing. Dropped. |

Ruled out:

- **Magic Mic** has had no commits since July 2021 and has no licence, so its code cannot be reused.
- **noise-suppression-for-voice** is healthy (17 contributors, 44 commits in the last year) but GPL. Equalizer APO is GPL too. Using their code would force this project to be GPL, and `nnnoiseless` already covers noise suppression.

Corrections to the first version of this section:

- **An open-source gain-sharing automixer does exist.** AudioManager has one, written for several mics in one room on one PC. It is a reference for the couples logic, which we adapt so the levels arrive from the other PC.
- **crispy is not an example of the `rubato` wiring.** It uses `rubato` only for transcription, not on the live path.
- **AudioManager's licence is clear.** The licence file, notice file, README and contributing guide all say Apache 2.0. Only the README badge is stale. Its name and logo are excluded.
- **sonero is stronger than a chain-order reference.** It also has a Windows mic path, though its Windows release has no noise suppression yet.

What this means:

- **Start a fresh small project and borrow.** Port or copy small pieces from the MIT and Apache projects, with credit in the README.
- **Clock drift is the common weak spot.** The mic and VB-CABLE run on separate clocks. noisegate and crispy do not handle that, and AudioManager throws audio away when the gap grows, which clicks. Only Vox corrects it smoothly. Phase 3 has to design this in from the start.
- **Most of these were written quickly with AI help.** noisegate took two hours, and most AudioManager commits carry an AI co-author line. The trustworthy ones have tests and a record of running on real hardware. Anything borrowed gets tested on your PCs.
- **The couples part has a reference now,** but the two-PC version is still ours to write.

### DeepFilterNet licence and status

- **Licence: settled.** On 6 November 2026 the author changed the README to say all code and model weights are dual-licensed MIT or Apache 2.0. The "non-commercial" note in noisegate's README is wrong.
- **Status: finished, not maintained.** It has 1,603 commits, almost all from 2021 to mid-2024. The licence note is the only commit in the last two years. It works, but expect no fixes.
- **RNNoise stays the default.** DeepFilterNet is an optional stronger setting.

### Health of the libraries the plan depends on

| Library | Last commit | Commits in the last year | Licence |
|---|---|---|---|
| `cpal` | 8 Dec 2026 | 511 | Apache 2.0 |
| `mdns-sd` | 6 Dec 2026 | 111 | Apache 2.0 or MIT |
| `rubato` | 13 Nov 2026 | 115 | MIT or Apache 2.0 |
| `nnnoiseless` | 28 Sep 2026 | 6 | BSD 3-Clause |
| `aec3` | 5 Dec 2026 | 39 | MIT or BSD 3-Clause |

`nnnoiseless` is quiet because it is a finished port, with releases since 2017. `aec3` is young, started in November 2025, and is only needed for level 3.

Not checked: issue trackers and current star counts, since the GitHub API was not available for these repositories.

## Publishing as open source

- **Licence: MIT.** It is the simplest, and it fits the libraries above, which are all permissively licensed (confirmed from their repositories). Borrowed Apache code keeps its notice, and GPL projects stay out.
- **VB-CABLE stays a separate download.** The README links to it. Bundling it would tie the project to VB-Audio's terms.
- **Unsigned downloads trigger a Windows warning.** That is fine for the two of you. For a public release, SignPath Foundation signs open-source projects for free and is worth a look.
- **Build for yourselves first.** Phases 0 to 3 target your two PCs. An installer, docs and other people's setups come after it works for you.

## Build plan

| Phase | What | Size | Done when |
|---|---|---|---|
| **0. Measure first** | A small script records each mic while you follow a two-minute routine, then prints the numbers | One evening | We know the separation in dB for each mic and which echo path you have |
| **1. Advisor** | App shell, mic picker, live meters, pairing, guided test, results and suggestions, apply Windows mic level | Medium | You follow the advice, re-test, and a friend on the call confirms the echo is gone |
| **2. Call check and live monitor** | Listening to Discord's output, a tray icon that flags bleed while you play | Small | The app catches echo during a real session without you running the test |
| **3. Mic chain** | Virtual mic through VB-CABLE, gain, noise suppression, partner-aware gate, settings filled in from calibration | Medium | Sonar's mic section is switched off and shouting no longer leaks |
| **4. Optional** | Cancellation, own signed driver, installer polish | Large, open-ended | Decided after phase 3 |

Phase 0 decides a lot. If your separation is already large, phase 1 may be the whole fix and phase 3 becomes a nice-to-have: in the later simulation a plain threshold let nothing through once the worst-case separation reached about 10 dB. Below that it leaks on loud moments, and the smart gate is needed. The detailed plan therefore measures first, then proves the mic chain in a real call without a window, then builds the full app.

Phase 0 in practice: the routine is silence, you talk, she talks, both talk. She runs it twice, once per mic, so we get numbers for all three mics. The script analyses the recordings on your own PCs and prints the levels, so no voice recordings leave the house or land in the repo. You paste the numbers back and we tune the plan to them.

## Risks and unknowns

- **The separation may be too small for any gate.** Then the honest output is hardware and position advice. The tool is still useful, but software alone will not fix it.
- **Anti-cheat.** I have not checked whether any game's anti-cheat objects to virtual audio devices. Test with the games you play before phase 3.
- **Clock drift between the mic and VB-CABLE.** The two run on separate clocks, and most of the projects reviewed get this wrong. Handled badly, it causes clicks or growing delay over a long session.
- **Wi-Fi jitter.** The live gate depends on timely level reports. The fail-safe covers drops, but it needs testing on Wi-Fi, not only cable.
- **Krisp's current free limits and Discord's current setting names** could not be confirmed. Sources conflict or are old, and Discord's developer docs were not reachable from this session.

## Next step

No questions for you are open. Technical questions that only your two PCs can answer are listed with defaults in [`docs/plan/09-decisions.md`](docs/plan/09-decisions.md). The next step is milestone M0 in [`docs/plan/06-milestones.md`](docs/plan/06-milestones.md), on your go-ahead.

## Sources

Your mics
- [Fifine AM8 product page](https://fifinemicrophone.com/products/fifine-ampligame-am8-microphone)
- [TechPowerUp: Fifine AmpliGame AM8 review](https://techpowerup.com/review/fifine-ampligame-am8)
- [Fifine A6V product page](https://fifinemicrophone.com/products/fifine-ampligame-a6v-microphone)

Existing tools
- [SteelSeries: how to eliminate noise from the microphone](https://steelseries.com/en-hr/blog/how-to-eliminate-noise-from-microphone-communication-869)
- [Discord: What is Krisp?](https://support.discord.com/hc/en-us/articles/360040843952)
- [Discord: voice input settings](https://support.discord.com/hc/en-us/articles/211376518)
- [Krisp product page, archived](https://webcf.waybackmachine.org/web/20220516044421/https://krisp.ai/product)
- [Intel: Krisp by 2Hz](https://www.intel.com/content/www/us/en/developer/articles/technical/clean-up-noise-pollution-with-krisp-by-2hz.html)
- [NVIDIA Broadcast FAQ](https://www.nvidia.com/broadcast-app-faq)
- [Tom's Guide: two Blue Yeti mics in one room](https://forums.tomsguide.com/threads/two-blue-yeti-mics-in-one-room.478632/)
- [Equalizer APO for mic processing](https://medium.com/incrediblemachine/how-to-improve-how-your-microphone-sounds-on-windows-for-free-without-virtual-cables-or-lag-bd0b02bf4aa)

Technique
- [Wikipedia: Automixer](https://en.wikipedia.org/wiki/Automixer)
- [Biamp: gain sharing vs gating automixer](https://support.biamp.com/Tesira/Programming/Gain_Sharing_vs._Gating_Automixer)
- [Q-SYS: gain-sharing automatic mic mixer](https://help.qsys.com/q-sys_9.3/content/Schematic_Library/auto_mixer.htm)
- [Auphonic multitrack algorithms](https://auphonic.com/help/algorithms/multitrack.html)
- [Personalized PercepNet](https://ar5iv.labs.arxiv.org/html/2106.04129)
- [Personalized DeepFilterNet2](https://arxiv.org/pdf/2404.08022.pdf)
- [Look Once to Hear](https://arxiv.org/html/2405.06289v3)

Windows audio and drivers
- [VB-Audio licensing](https://vb-audio.com/Services/licensing.htm)
- [Virtual Audio Driver](https://github.com/VirtualDrivers/Virtual-Audio-Driver)
- [Microsoft: SysVAD sample driver](https://learn.microsoft.com/en-us/samples/microsoft/windows-driver-samples/sysvad-virtual-audio-device-driver-sample)
- [Microsoft: attestation signing](https://learn.microsoft.com/en-ca/windows-hardware/drivers/dashboard/code-signing-attestation)
- [Microsoft Q&A: Trusted Signing and the hardware program](https://learn.microsoft.com/en-us/answers/questions/5866910/hardware-program-verification-using-azures-trusted)
- [Microsoft: per-app loopback capture](https://learn.microsoft.com/en-us/windows/win32/api/audioclientactivationparams/ns-audioclientactivationparams-audioclient_activation_params)
- [Microsoft: application loopback sample](https://learn.microsoft.com/en-us/samples/microsoft/windows-classic-samples/applicationloopbackaudio-sample/)
- [miniaudio issue on the loopback build number](https://www.github.com/mackron/miniaudio/issues/484)

Open-source projects reviewed
- [noisegate](https://github.com/yashsomalkar/noisegate)
- [AudioManager](https://github.com/Sdomit/AudioManager)
- [crispy](https://github.com/sleep3r/crispy)
- [Vox](https://github.com/samsam07/Vox)
- [sonero](https://github.com/Tatsu21/sonero)
- [Magic Mic](https://www.github.com/audo-ai/magic-mic)
- [noise-suppression-for-voice](https://www.github.com/werman/noise-suppression-for-voice)

Libraries and Discord
- [cpal](https://docs.rs/crate/cpal/latest)
- [mdns-sd](https://docs.rs/crate/mdns-sd/latest)
- [nnnoiseless](https://github.com/jneem/nnnoiseless)
- [DeepFilterNet](https://github.com/rikorose/deepfilternet)
- [aec3](https://github.com/rubybit/aec3-rs)
- [rubato](https://github.com/HEnquist/rubato)
- [Discord RPC documentation](https://docs.discord.com/developers/topics/rpc)
- [discord-api-types: OAuth2 scopes](https://discord-api-types.dev/api/discord-api-types-v10/enum/OAuth2Scopes)
