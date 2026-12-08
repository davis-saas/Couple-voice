# Couple Voice: investigation and plan

Nothing is built yet. This is what I found, how the tool could work, and the order I would build it in.

## Short version

- The idea is sound, and I found no consumer tool that does it. Every existing mic tool works on one PC alone. None measures how much of your voice lands in your partner's mic, and none lets the two mics know about each other.
- Build it in three levels, and stop as soon as the problem is gone:
  1. **Advisor** (what you described). Both PCs connect over the home network, you each talk for a few seconds, and the app tells you exactly what to change. It installs no driver and does not touch your audio.
  2. **Partner-aware gate** (the Sonar replacement). The app sits between your mic and Discord and mutes your mic whenever the sound in it is your partner and not you. It knows that because the other PC tells it, live.
  3. **Cancellation** (only if level 2 is not enough). The app subtracts your partner's voice from your mic. This is the hard one.
- Before writing any app, spend one evening recording both mics during a normal session and measuring the numbers. That tells us whether level 1 alone will fix it for you.

I assumed both PCs run Windows (Sonar is Windows-only) and that you talk over Discord. The questions at the end check that.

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

- Headset mic 5 cm from your mouth, partner 2 m away: about 32 dB of separation in theory.
- Desk mic 30 cm from your mouth, partner 2 m away: about 16 dB.

Real rooms reflect sound, so expect less than that. A gate set between the two levels passes you and blocks her. It stops working when:

- Automatic gain or automatic sensitivity is on. Both turn the quiet bleed up or the threshold down while you are silent.
- The mic is far from your mouth or the gain is high.
- She laughs or shouts. The bleed jumps over a fixed threshold.

That last case is why a fixed gate "sometimes" fails, and it is what the partner-aware gate fixes.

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

For each mic the app then knows three numbers: your voice level, the bleed level, and the noise floor. The gap between the first two is the **separation**, and it decides the advice:

| Separation | Verdict | Advice |
|---|---|---|
| 15 dB or more | A plain gate will do | Exact gate threshold, halfway between the two levels |
| 6 to 15 dB | Tight | Threshold, plus position and gain changes, plus the partner-aware gate |
| Under 6 dB | A gate cannot separate you | Move or change the mic, or use push-to-talk |

These bands are my starting guesses and need tuning against real recordings.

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

- **Short delay on purpose.** Her level report can arrive a few milliseconds after her voice reaches your mic, so the app holds your mic back by 10 to 20 ms to decide first. Target: under about 50 ms added in total.
- **Fail-safe.** If the link to the other PC drops, the gate falls back to the fixed threshold from calibration. Your mic never gets stuck muted.
- **Only loudness numbers cross the network** during play, not audio. Audio snippets are exchanged only during the calibration test, stay on your home network, and are not saved.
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
| Noise suppression, stronger | DeepFilterNet | MIT or Apache licence, runs in real time on a laptop CPU, at least 20 ms latency |
| Echo-canceller maths for level 3 | `aec3` | Pure-Rust port of the WebRTC echo canceller |

A C#/.NET app would be quicker to prototype on Windows, but heavier to ship. I would only go that way if you have someone who prefers C#.

**Connecting the two PCs.** No cloud server is needed. Each app announces itself on the home network, and they talk directly. A manual "enter the other PC's address" box covers networks that block discovery. Windows will show its firewall prompt on first run.

**Why not a web page.** Browsers only allow mic access on secure pages or on the PC itself, so one PC cannot serve the page to the other over the home network. A web page also cannot act as a microphone for Discord. It has to be a small app on both PCs.

**Getting processed audio into Discord (level 2 only).** Windows has no built-in virtual microphone, so there are three options:

| Option | How | Trade-off |
|---|---|---|
| **VB-CABLE** (recommended first) | The app plays the cleaned mic into the cable, Discord uses the cable as its mic | A separate free driver. VB-Audio allows bundling it in an installer as long as users can see it is their donationware product. |
| Our own virtual mic driver | Build on Microsoft's sample driver | Publishing a driver needs an EV code-signing certificate and Microsoft's hardware program. The open-source Virtual Audio Driver project is still beta and needs Windows test mode. Only worth it for a public release. |
| System effect on the mic (the Equalizer APO approach) | No virtual device at all | Reports of app-specific problems, and our gate would need live network data inside the Windows audio service. Unproven. |

**Applying settings automatically.**

- The Windows mic level can be set by the app.
- Discord does have a way for apps to change voice settings, but it is a closed beta that is not accepting new developers. Plan on showing the exact numbers to type in.
- Sonar has no official way for other apps to change its settings.

**Listening to what Discord plays (the call check).** Windows can capture the audio of one app only. Microsoft documents this from build 20348, which in practice means Windows 11. On Windows 10 the app would capture all PC sound and ask you to pause the game during the check.

## Build plan

| Phase | What | Size | Done when |
|---|---|---|---|
| **0. Measure first** | Record both mics during a normal session, analyse with a throwaway script | One evening | We know your separation in dB and which echo path you have |
| **1. Advisor** | App shell, mic picker, live meters, pairing, guided test, results and suggestions, apply Windows mic level | Medium | You follow the advice, re-test, and a friend on the call confirms the echo is gone |
| **2. Call check and live monitor** | Listening to Discord's output, a tray icon that flags bleed while you play | Small | The app catches echo during a real session without you running the test |
| **3. Mic chain** | Virtual mic through VB-CABLE, gain, noise suppression, partner-aware gate, settings filled in from calibration | Large | Sonar's mic section is switched off and shouting no longer leaks |
| **4. Optional** | Cancellation, own signed driver, installer polish | Large, open-ended | Decided after phase 3 |

Phase 0 decides a lot. If your separation is already above 15 dB, phase 1 is likely the whole fix and phase 3 becomes a nice-to-have.

## Risks and unknowns

- **The separation may be too small for any gate.** Then the honest output is hardware and position advice. The tool is still useful, but software alone will not fix it.
- **Anti-cheat.** I have not checked whether any game's anti-cheat objects to virtual audio devices. Test with the games you play before phase 3.
- **Wi-Fi jitter.** The live gate depends on timely level reports. The fail-safe covers drops, but it needs testing on Wi-Fi, not only cable.
- **Per-app capture on Windows 10.** The documented minimum build is disputed, so it needs a real test.
- **Krisp's current free limits and Discord's current setting names** could not be confirmed. Sources conflict or are old, and Discord's developer docs were not reachable from this session.

## Questions for you

1. Are both PCs on Windows 10 or 11?
2. What mics and headphones do you each use: headset boom mic or desk mic, closed or open headphones, or speakers?
3. Is the call on Discord, in-game chat, or both?
4. Is this for the two of you, or something you want to publish? That decides how much the driver and licensing matter.
5. Roughly how far apart do you sit?

## Sources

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

Libraries and Discord
- [cpal](https://docs.rs/crate/cpal/latest)
- [mdns-sd](https://docs.rs/crate/mdns-sd/latest)
- [nnnoiseless](https://github.com/jneem/nnnoiseless)
- [DeepFilterNet](https://github.com/rikorose/deepfilternet)
- [aec3](https://docs.rs/crate/aec3/0.1.8)
- [Discord RPC documentation](https://docs.discord.com/developers/topics/rpc)
- [discord-api-types: OAuth2 scopes](https://discord-api-types.dev/api/discord-api-types-v10/enum/OAuth2Scopes)
