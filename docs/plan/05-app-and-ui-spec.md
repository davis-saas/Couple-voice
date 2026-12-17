# 05. App logic and interface specification

`cv-app` holds all behaviour. The Tauri crate and the React interface only show state and forward
clicks. `cv-probe` drives the same `cv-app` code from a terminal.

## 1. Controller

One async task owns all state. It receives `Command`s from the interface, events from the audio
streams, the link and discovery, and timer ticks. It is the only writer of `AppState`. After any
change it calls `UiSink::state` (at most 10 times a second; changes in between are merged).

### 1.1 Modes

| Mode | Streams | Reports sent | Use |
|---|---|---|---|
| `off` | None | No | App idle |
| `monitor` | Capture | Yes | Advisor, calibration, live meters |
| `process` | Capture and render | Yes | Mic chain |

Changing mode never restarts the capture stream unless the device changed. `process` needs an
output device; if none is set or it cannot be opened, the mode stays `monitor` and a notice with
code `CABLE_MISSING` or `AUDIO_OPEN_FAILED` is sent.

### 1.2 Startup

1. Create the data folder. Take the instance lock: open `instance.lock` in the data folder and
   lock it with `std::fs::File::try_lock`. If another copy holds it (the app, or `cv-probe`),
   stop with `ALREADY_RUNNING`. Start logging (architecture section 10). Load `config.json`,
   `peers.json`; load or create `identity.json`.
2. Bind the network node on the configured port. Start discovery. If a trusted partner is known,
   dial it once at its last address (`04-network-protocol.md` section 4).
3. List devices. If the stored input device exists, start the stream in the stored mode. On the
   very first run the mode is `off` until a microphone is chosen.
4. Start timers: meters 30 Hz, volume poll 1 Hz, device poll every 2 s, ping every 2 s.

Settings on the first run: `autostart` off, `close_to_tray` on, `port` 47800, preset Strict, noise
suppression on, gate on, stale policy `keep_voice`, queue size 2.

Time: the controller takes `now` from `AppDeps.clock` for everything it compares with audio
(calibration steps, the solo check, the call check, the latency test). Ordinary housekeeping
timers (polls, retries, debounce) use tokio time.

### 1.3 Stream supervision

- `CaptureSink::on_error` or a failed open sets `stream = error` with a code, stops the streams,
  and retries after 0.5, 1, 2 and then every 5 seconds.
- The device poll compares device IDs. If the chosen input disappears: `AUDIO_DEVICE_GONE`, keep
  retrying. When it returns, the stream restarts on its own.
- A change of input device sends `device_changed` to the partner and reloads the profile.

### 1.4 Profile and parameters

`params_for(profile, chain, norm_offset_db) -> EngineParams` is a pure function:

- No profile: defaults from the DSP spec, `calibrated = false`, `partner_aware = false`.
- With a profile: `t_noise`, `t_static` (or `t_block` by stale policy), `w_ms`, `out_gain_db` from
  `derived`; `c_hi_db`, `m_open_db`, `m_keep_db` from the preset; then any Advanced overrides the
  user set.
- Output volume: `chain.out_gain_db` is null until the user moves the slider. Null means "use the
  calibrated value" (`derived.out_gain_db`, or 0 without a profile). A number replaces it. The
  slider shows the value in effect; "Reset to calibrated values" sets it back to null and clears
  the overrides.
- `chain.out_queue_frames` (2 to 6, default 2) is the output queue's `target`. It is not part of
  `EngineParams`; changing it restarts the render side only.

The parameters now in the engine are published as `chain.effective`, so that the interface, the
tests and `cv-probe` can show them.

The profile file is chosen by `(my mic id_hash, partner instance_id, partner mic id_hash)`.
`id_hash` is the 32-bit FNV-1a hash of the device ID string as 8 hexadecimal characters.

A profile is `stale` when the absolute `norm_offset_db` exceeds 6 dB or it is older than 90 days.
A stale profile still works; the interface suggests a new calibration.

### 1.5 Calibration

The controller implements the message flow of `04-network-protocol.md` section 5.3 and the analysis
of `03-dsp-spec.md` section 3. Rules:

- Calibration needs: link trusted and connected, both modes `monitor` or `process`, both
  microphones chosen. Otherwise Start is disabled with the reason shown.
- The guest sees a prompt "Anna wants to run the microphone test" with Accept and Not now.
- During a step the controller collects telemetry into preallocated buffers (at most 1100 frames
  per step). The series of both listener steps are kept until the coupling is computed.
- When the guest has accepted, both sides set `norm_offset_db` to 0 and note the current input
  volume (DSP spec 2.4). After an abort the old offset comes back.
- While calibration runs, the gate is forced open in `process` mode so friends in a call are not
  cut off unexpectedly; the wizard's first page tells the user to mute in Discord.
- After a failed step the host decides: retry, continue anyway (only for
  `CAL_LISTENER_NOT_SILENT`) or cancel. The guest sees the reason and waits; it can cancel.
- On success both sides save the profile and recompute advice.
- While a trace is being recorded, the markers of DSP spec 9 are written to it.
- Step lengths and the countdown come from `AppDeps.cal_timing` on the host and travel in
  `cal_start`.

The calibration logic is a state machine without I/O, `cv_app::calibration::Orchestrator`. Its
inputs are control messages from the partner, commands from the user, one `Telemetry` per frame and
the clock time. Its outputs are control messages to send, `calibration` state changes and, at the
end, the profile. The controller only feeds it and carries out what it returns. This lets the whole
flow be tested on virtual time without a network (`07-testing-and-validation.md` section 2).

### 1.6 Advice actions

| Action | Effect | Undo |
|---|---|---|
| `ChangeInputVolumeDb(delta)` | Read the volume, compute the scalar that gives `level_db + delta` (search the scalar range by reading back `level_db`; at most 8 steps), set it | Sets the stored previous scalar |
| `OpenMicChain` | Navigates to the Mic chain screen | |
| `StartCalibration` | Sends the command | |

After a volume change the profile's `norm_offset_db` updates on the next poll, so the gate keeps
working without a new calibration.

### 1.7 Solo check

`run_solo_check` needs a running capture stream and no partner. The controller shows a 3-second
countdown, records 5 seconds of quiet, shows another countdown, records 10 seconds of talking, and
runs `analyse_silence`, `analyse_talker` and `advise_solo` (DSP spec 3.2, 3.3 and 6). It fails with
`CAL_NOT_SILENT` or `CAL_TOO_QUIET` exactly as a calibration step would. It analyses measured
levels (telemetry level plus `norm_offset_db`) and does not change the offset.

The result goes to `solo_check`. Its advice also goes into `advice`: for the four IDs that the solo
check can produce, the newest measurement wins, whether it came from a calibration or a solo check.

### 1.8 Call check

Rules for the flow of `04-network-protocol.md` section 5.4 and the analysis of DSP spec 7:

- Needs: link trusted and connected, both streams running, no calibration in progress.
- The guest sees "Anna wants to run the call check" with Accept and Not now.
- In its own round, each PC opens a loopback stream on the playback device (`devices.check_playback`,
  or the Windows default output when that is null), records its own `L_det` and the loopback level
  for `duration_ms`, closes the loopback stream and runs the analysis.
- The gate keeps working normally during the check. The point is to test the chain as it is used.
- A loopback stream that cannot be opened ends the check with `CHECK_LOOPBACK_FAILED`.

### 1.9 Latency test and traces

- `run_latency_test` needs mode `process` and a capture device whose name contains "CABLE Output".
  The controller opens that device as a second capture stream, forces the gate open for 3 seconds
  while the user talks, runs the analysis of DSP spec 8 and closes the stream. Both capture sinks
  send their 1 ms envelopes (10 values per frame) to the controller through the latency queue of
  the architecture's queue table; the microphone's sink does so only while a test runs. Codes:
  `LATENCY_NO_CABLE`, `LATENCY_NO_SPEECH`.
- `start_trace` writes a `.cvtrace` file into `traces/` in the data folder for the given number of
  minutes, or until `stop_trace`. While a trace runs, the capture sink copies each frame's levels
  and the reports it drained into the trace queue; a task outside the audio thread writes the
  lines and the markers.

## 2. Types shared with the interface

All derive `serde::Serialize`, `serde::Deserialize` and `ts_rs::TS`. Enums use
`#[serde(tag = "type", rename_all = "snake_case")]`. TypeScript files are generated into
`app/src/ipc/bindings/` and committed. CI fails if they are out of date.

### 2.1 `AppState`

| Field | Type | Notes |
|---|---|---|
| `app_version` | string | |
| `me` | `{ instance_id, name, port, data_dir }` | `port` is the port really bound |
| `devices` | `{ inputs[], outputs[], selected_input, selected_output, check_playback, cable_present, input_volume }` | `cable_present`: an output whose name contains "CABLE Input" exists. `check_playback`: the device the call check listens to, null for the Windows default |
| `mode` | `off` \| `monitor` \| `process` | |
| `stream` | `stopped` \| `starting` \| `running` \| `error { code, message }` | |
| `link` | `idle` \| `connecting { target }` \| `pairing` \| `connected { reports_ok }` \| `reconnecting { since_s }` | `reports_ok` turns false when no level report arrived for 1 s |
| `discovered` | `[{ instance_id, name, addr, trusted }]` | |
| `peers` | `[{ instance_id, name, last_seen_utc }]` | Trusted partners, from `PeerEvent::Trusted` |
| `pairing` | null or `{ peer_name, code, i_accepted, they_accepted }` | |
| `partner` | null or `{ instance_id, name, mic, mode, app_version }` | |
| `calibration` | See 2.2 | |
| `profile` | null or `{ created_utc, stale, me, partner }` | `me` and `partner` are the two halves of the stored profile, complete (DSP spec 3.8) |
| `advice` | `[{ id, severity, title, body, action: null \| { kind, label }, applied }]` | `kind`: `change_volume`, `open_mic_chain` or `start_calibration`. Text is produced in Rust so `cv-probe` prints the same words |
| `chain` | `{ preset, ns_enabled, gate_enabled, bypass, out_gain_db, stale_policy, out_queue_frames, overrides, partner_mode_active, effective }` | `out_gain_db`: null or a number (section 1.4). `overrides`: `{ t_noise_db, t_static_db, c_hi_db, m_open_db, m_keep_db, hyst_db, hold_ms, hold_partner_ms, w_ms, range_db }`, each null or a number. `effective`: the `EngineParams` now in the engine, including `norm_offset_db` |
| `session` | `{ since_utc, opens, open_s, closed_noise_s, blocked_partner_s, closed_threshold_s, bypass_used, underruns, overruns, splices, silent_drops, silent_inserts, late_raises, stale_events, stream_restarts, rtt_ms, reports_lost_pct }` | Counted since the app started or the mode last left `off`. `rtt_ms` and `reports_lost_pct` are filled whenever a link is up |
| `solo_check` | `idle` \| `countdown { phase, ms_left }` \| `recording { phase, ms_left }` \| `done { noise_n90_db, own_p50_db, max_peak_db, clipped, speech_s }` \| `failed { code }` | `phase` is `quiet` or `talk`. Levels are raw levels |
| `call_check` | `idle` \| `asking_partner` \| `incoming { from }` \| `countdown { i_talk, ms_left }` \| `recording { i_talk, ms_left }` \| `done { mine, partners, i_am_host }` \| `failed { code }` | `mine` and `partners` are `{ outcome, echo_level_db, echo_delay_ms }` for the round where I talked and the round where my partner talked |
| `latency_test` | `idle` \| `running` \| `done { ms }` \| `failed { code }` | |
| `trace` | `idle` \| `recording { seconds_left, path }` | |
| `settings` | `{ autostart, close_to_tray, port }` | Defaults: off, on, 47800 |

### 2.2 `calibration`

`idle` \| `asking_partner` \| `incoming { from }` \|
`countdown { step, index, total, i_talk, ms_left }` \|
`recording { step, index, total, i_talk, ms_left }` \| `analysing { step }` \|
`step_failed { step, errors, can_continue, i_decide }` \| `done` \| `aborted { reason }`.

`i_decide` is true on the host, whose user chooses what happens after a failed step. `reason` is
one of `cancelled`, `timeout`, `mic_lost`, `link_lost`, `declined`, `busy`, `no_mic`; the last three
mean the partner did not start the test, and come with the notice `CAL_DECLINED`,
`CAL_PARTNER_BUSY` or `CAL_PARTNER_NO_MIC`.

### 2.3 `Command`

| Command | Fields |
|---|---|
| `set_name` | `name` |
| `refresh_devices` | |
| `select_input`, `select_output` | `id` |
| `set_mode` | `mode` |
| `connect` | `target`: `{ instance_id }` or `{ addr }` |
| `disconnect` | |
| `forget_peer` | `instance_id` |
| `pair_answer` | `accept` |
| `start_calibration`, `cancel_calibration`, `cal_retry_step`, `cal_continue_anyway` | |
| `cal_answer` | `accept` |
| `apply_advice`, `undo_advice` | `id` |
| `set_chain` | Any subset of `preset`, `ns_enabled`, `gate_enabled`, `bypass`, `out_gain_db`, `stale_policy`, `out_queue_frames`, `overrides`. A given `overrides` object replaces the stored one |
| `run_solo_check`, `cancel_solo_check`, `run_latency_test` | |
| `run_call_check`, `cancel_call_check`, `call_check_retry_round` | |
| `call_check_answer` | `accept` |
| `select_check_playback` | `id` or null |
| `start_trace` | `minutes` |
| `stop_trace` | |
| `export_diagnostics` | `path` |
| `set_settings` | Any subset of `settings` |

### 2.4 `Meters` (30 per second)

`raw_db`, `det_db`, `peak_db`, `clipped`, `partner_db` (the envelope, or null), `gate`
(`closed`, `open`, `hold`), `reason` (`none`, `noise`, `partner`, `threshold`, `bypass`), `gain`,
`t_open_db`.

### 2.5 Notices and error codes

`Notice { level: info | warning | error, code, message }`. Codes:

| Code | Message |
|---|---|
| `AUDIO_NO_INPUT` | "No microphone found." |
| `AUDIO_DEVICE_GONE` | "The microphone was unplugged. Waiting for it to come back." |
| `AUDIO_OPEN_FAILED` | "Could not open the audio device. Another app may be using it exclusively." |
| `CABLE_MISSING` | "VB-CABLE is not installed, so the mic chain cannot start." |
| `NET_BIND_FAILED` | "Could not open the network port. Check the firewall." |
| `NET_CONNECT_FAILED` | "Could not reach your partner's PC." |
| `NET_VERSION_MISMATCH` | "Your partner runs a different version of Couple Voice." |
| `PAIR_FAILED` | "Pairing was cancelled or the codes did not match." |
| `CAL_TIMEOUT`, `CAL_PARTNER_BUSY` | "Your partner's PC did not answer." / "Your partner's app is busy." |
| `CAL_DECLINED`, `CAL_PARTNER_NO_MIC` | "Your partner chose not to run the test now." / "Your partner has not chosen a microphone yet." |
| `CAL_NOT_SILENT`, `CAL_TOO_QUIET`, `CAL_NO_PARTNER_SIGNAL`, `CAL_LISTENER_NOT_SILENT` | Step errors, with the texts of DSP spec 3.2 to 3.4 |
| `CAL_NOISY_ROOM`, `CAL_CLIPPED`, `CAL_LOUD_NOT_LOUDER` | Step warnings: "The room is noisy. The result still counts." / "Your microphone distorted on loud moments." / "The loud step was hardly louder than the normal one." |
| `NET_PARTNER_LEFT` | "Your partner closed Couple Voice." |
| `NOT_AVAILABLE` | "That is not possible right now." Sent when a command cannot be carried out in the current state |
| `ALREADY_RUNNING` | "Couple Voice is already running on this PC." |
| `CHECK_TIMEOUT`, `CHECK_DECLINED` | "Your partner's PC did not answer." / "Your partner chose not to run the call check now." |
| `CHECK_LOOPBACK_FAILED` | "Could not listen to the playback device." |
| `LATENCY_NO_CABLE`, `LATENCY_NO_SPEECH` | "The delay can only be measured through VB-CABLE." / "We did not hear you. Try again and keep talking." |
| `VOLUME_SET_FAILED` | "Windows did not accept the new input volume." |
| `PROFILE_SCHEMA_NEWER`, `CONFIG_CORRUPT` | "This file was written by a newer version." / "Settings were damaged and have been reset." |

## 3. Tauri shell

| Item | Value |
|---|---|
| Product name | Couple Voice |
| Identifier | `dev.couplevoice.app` |
| Window | Label `main`, 460 × 720, minimum 420 × 600, title "Couple Voice" |
| Commands | `cv_command(command: Command)`, `cv_get_state() -> AppState` |
| Events | `cv://state`, `cv://meters`, `cv://notice` |
| Plugins | `single-instance`, `autostart`, `opener`, `dialog` |
| Bundle target | `nsis`, per-user install |

Tray:

- Tooltip: "Couple Voice: mic chain on, connected" and similar.
- Left click opens the window. Menu: Open, Mode (Off, Monitor, Mic chain), Bypass (check mark),
  Quit.

Closing the window:

- If `close_to_tray` is on and the mode is not `off`, the window is destroyed and the process keeps
  running. `RunEvent::ExitRequested` is prevented unless the user chose Quit. Opening from the tray
  builds a new window. The point of destroying it is that the WebView2 processes exit; H2 confirms
  this in Task Manager.
- Otherwise closing the window quits.

Autostart launches with `--minimized`, which starts without a window.

The `UiSink` implementation emits events only when a window exists.

## 4. Front end

```
app/src/
├─ main.tsx  App.tsx
├─ ipc/
│  ├─ bindings/        generated TypeScript types
│  ├─ client.ts        send(command), getState(), on state/meters/notice
│  └─ mock.ts          in-browser fake backend driven by fixtures
├─ store/              one Zustand store: state, meters, notices
├─ screens/            Setup, Home, Pair, Calibrate, Results, MicChain, CallCheck, Settings
├─ components/         LevelMeter, GateLamp, VerdictBadge, AdviceCard, StepTimer, CodeDisplay, DeviceSelect, Banner
├─ fixtures/           AppState snapshots as JSON, one per interesting situation
└─ styles/             tokens.css, app.css
```

Rules:

- The interface holds no business logic. It renders `AppState` and sends `Command`s.
- `client.ts` uses the mock when `window.__TAURI_INTERNALS__` is missing. The mock loads the
  fixture named in `?fixture=` and animates meters. This is how agents see the interface in a
  normal browser.
- Meters are drawn on a `<canvas>` from the meters event, outside React state, so 30 updates a
  second do not re-render the tree.
- No component library. Plain CSS with variables. Dark theme only in version 1.
- All visible text is in English, short, and free of audio jargon. Numbers always carry a unit.
- Keyboard: every control reachable by Tab, visible focus ring. Colour is never the only signal:
  the gate lamp also shows a word.

Fixtures to create (each is also a Playwright screenshot):

`first-run`, `no-partner`, `solo-result`, `discovered-untrusted`, `pairing-code`,
`connected-uncalibrated`, `cal-incoming`, `cal-countdown-i-talk`, `cal-recording-partner-talks`,
`cal-step-failed`, `results-excellent`, `results-good`, `results-poor`, `chain-on-partner-aware`,
`chain-on-static-fallback`, `chain-cable-missing`, `reconnecting`, `mic-unplugged`,
`call-check-incoming`, `call-check-pass`, `call-check-fail`, `settings`. That is 22.

## 5. Screens

### Setup (first run only)

1. "What should your partner see as your name?" Text field, default the computer name.
2. "Which microphone do you use?" Device list with a live meter. "Speak and watch the bar move."
3. "Windows will ask about the firewall. Choose Allow on private networks."
4. Continue to Pair.

### Home

| Area | Content |
|---|---|
| Top bar | "Couple Voice". Connection pill: "Connected to Anna-PC", "Connected, updates delayed" (when `reports_ok` is false), "Not connected", "Reconnecting…" |
| Your microphone | Device name. Level meter with a marker at the current opening threshold. Gate lamp with a word: "Open", "Closed: quiet", "Closed: partner talking", "Bypassed". Button "Check my microphone" (works without a partner). While it runs: "Stay quiet." with a 5-second timer, then "Now talk in your normal gaming voice." with a 10-second timer. Afterwards one line, for example "Background noise -70 dB · Your voice -30 dB · No distortion", and any advice cards from the check |
| Partner | Name, microphone name, their level meter. "Not connected" state with a Pair button |
| Status | Verdict badge and one sentence, for example "Separation 15 dB. Clean with the smart gate." The number is `sep_typ`. Button: Calibrate or Calibrate again. Banner when the profile is stale or missing |
| Mode | Three-way switch: Off, Monitor, Mic chain |
| Footer | "Blocked partner for 2 min 14 s this session · 0 dropouts" |

### Pair

- List of copies found on the network, each with Connect. "Searching…" while empty, and after 10
  seconds a hint: "Is Couple Voice open on the other PC? Are both PCs on the same network?"
- "Connect by address" field.
- Code view: the six digits large, "Check that both PCs show the same number.", buttons "They
  match" and "They differ". After pressing: "Waiting for your partner to confirm."
- Trusted partners list with Forget.

### Calibrate

Intro page, checklist:

- "Both of you wear headphones."
- "Microphones are where they are when you play."
- "Mute yourselves in Discord, or leave the call, for one minute."
- "Turn game sound off."

Step page: step number "2 of 5", a large instruction, a countdown ring, the live meter, and for
talking steps the text to read.

| Step | Talker sees | Listener sees |
|---|---|---|
| `silence` | "Both stay quiet." | Same |
| normal | "Read this aloud in your normal gaming voice." plus the text | "Stay quiet. Your partner is talking." |
| loud | "Now loud, like an exciting moment." plus the shout lines | "Stay quiet. Your partner is talking loudly." |

Text to read (normal): "We are testing the microphones. I am talking at the volume I use when we
play. The app is measuring how much of my voice reaches the other microphone. I keep talking until
the timer ends. One, two, three, four, five, six, seven, eight, nine, ten."

Shout lines (loud): "Behind you! Go, go, go! Push now! Nice shot! Watch out! Let's go!"

Failure page: the message for each error code. On the host (`i_decide`): Retry, Cancel, and for
`CAL_LISTENER_NOT_SILENT` also Continue anyway. On the guest: "Waiting for <host's name> to
choose." and Cancel. Warnings of a passed step appear as one line under the instruction of the
next step.

### Results

Two columns, You and Partner. Per column: verdict badge; "Separation" (`sep_typ`, how far the
normal voice is above the other person's normal voice at this microphone); "When your partner is
loud" (`sep_worst`); own level; bleed level; noise floor. Under it, the advice list for this PC's
microphone. The partner's advice is shown on the partner's PC.

Advice card: severity mark, title, body, and when there is an action a button with the action
label. What the button does depends on the action kind: `change_volume` sends `apply_advice`, and
afterwards the card shows "Done" and Undo; `open_mic_chain` opens the Mic chain screen;
`start_calibration` sends `start_calibration`. Only `change_volume` has an Undo.

### Mic chain

| Control | Notes |
|---|---|
| Output device | Default "CABLE Input (VB-Audio Virtual Cable)". If missing: banner with "Get VB-CABLE" (opens `https://vb-audio.com/Cable/`) and "Check again" |
| Noise suppression | Switch |
| Gate | Switch. Under it: "Smart gate active" or "Plain threshold: not calibrated / partner not connected" |
| Preset | Strict, Balanced, Relaxed, each with one line of explanation |
| Output volume | Slider, -12 to +18 dB. Shows the value in effect (`chain.effective.out_gain_db`) |
| Bypass | Switch |
| Measure delay | Button. Result: "The mic chain adds about 72 ms." |
| Discord settings | Collapsible list from advice `A-DISCORD-CHAIN` |
| Advanced | One field per entry of `chain.overrides`, showing the value in effect from `chain.effective` and marked when overridden; stale policy; queue size. "Reset to calibrated values" |

### Call check

Instructions: "Join a voice channel with only the two of you. Unmute each other. Pause game sound."
A list "Where do you hear Discord?" with the playback devices, default "Windows default". Start.
The partner's PC asks "Anna wants to run the call check." with Accept and Not now. Then for each
person in turn: "Anna: talk for 8 seconds." Result per direction: "Pass: your voice did not come
back through Ben's microphone." or "Fail: your voice came back at -31 dB, 180 ms late." or "We did
not hear you. Try again and keep talking for 8 seconds." The Try again button is on the PC that
started the check (`i_am_host`); the other PC shows "Waiting for <name>".

### Settings

Name; start with Windows; keep running in the tray; network port; when the link drops (keep my
voice, or block partner); trusted partners; record a trace (1, 3 or 5 minutes); export
diagnostics; open data folder (the opener plugin with `me.data_dir`); version and licences.

## 6. Advice text

Produced by `cv_core::advice::render`. Numbers are rounded to whole dB. A negative `need_db` cannot
happen, because each rule only fires below its target.

| ID | Title | Body |
|---|---|---|
| `A-CLIP` | "Your microphone is distorting" | "Your loudest moments hit the limit. Lower the Windows input volume by {reduce_db} dB." Action: "Lower it for me" |
| `A-GAIN-LOW` | "Your microphone is set quite low" | "Your normal voice measures {p50} dB. Raising the Windows input volume by {raise_db} dB gives a healthier level. This does not change how much of your partner it picks up." Action: "Raise it for me" |
| `A-GAIN-HIGH` | "Your microphone is set quite high" | "Your loud voice measures {p90} dB, close to the limit. Lower the Windows input volume by {reduce_db} dB." Action: "Lower it for me" |
| `A-NOISE` | "The room is noisy" | "Background noise measures {n90} dB. Keep noise suppression on." |
| `A-PLACE` | "Move the microphone closer to your mouth" | For `target = good`: "Your voice is only {sep_db} dB above your partner's at your microphone. Halving the distance to your mouth adds about 6 dB. For a clean result you need about {need_db} dB more, so aim for roughly 1/{factor} of the current distance, then lower the input volume by the same amount. Turning the volume down alone does not help: it lowers both voices equally." For `target = excellent`: "With the smart gate your result is already clean. To manage with a plain threshold instead, your voice needs about {need_db} dB more above your partner's loudest moments. Halving the distance to your mouth adds about 6 dB, so aim for roughly 1/{factor} of the current distance, then lower the input volume by the same amount." |
| `A-AIM` | "Point the back of the microphone at your partner" | "Your microphone hears least from behind. Turn it so its back faces your partner and its front faces you." |
| `A-HEADSET` | "Try the headset microphone" | "A microphone right at your mouth picks up far less of the room. If you have a headset microphone, calibrate with it and compare." |
| `A-USE-CHAIN` | "Turn on the mic chain" | "At your microphone, your partner's loudest moments measure {bleed_loud} dB and your own quieter words {own_low} dB. One fixed threshold cannot tell those apart. The smart gate can, because it knows when your partner is talking." Action: "Open Mic chain" |
| `A-PLAIN-THRESHOLD` | "A simple threshold is enough" | "Even at your partner's loudest, your voice stays {sep_worst} dB above theirs at your microphone. In Discord, turn off automatic input sensitivity and set it near {t_static_raw} dB. Raise it a little if your partner still gets through." |
| `A-LINK-SLOW` | "The connection between your PCs is slow" | "Loudness updates arrive about {lag_ms} ms late. The app now waits {w_ms} ms to compensate. A network cable or 5 GHz Wi-Fi on both PCs would shorten this." |
| `A-MUTE-EACH-OTHER` | "Mute each other in Discord" | "You hear each other in the room already. Right-click your partner in the voice channel and choose Mute, on both PCs. This removes the doubled voice in your own headphones." |
| `A-DISCORD-CHAIN` | "Discord settings for the mic chain" | "1. Input device: CABLE Output (VB-Audio Virtual Cable). 2. Input sensitivity: turn off automatic and move the slider fully left. 3. Noise suppression: None. 4. Echo cancellation: off. 5. Automatic gain control: off." |
| `A-RECALIBRATE` | "Run the test again" | "After a change, run the microphone test again to see the new result." Action: "Start the test" |

The Discord setting names could not be checked against Discord's own documentation during
planning. H1 includes checking them on the user's PC and correcting this text.

## 7. `cv-probe` output

`cv-probe` prints the same numbers and the same advice text as the app, as plain text of at most 80
columns, and writes a report file. Every command ends by printing the path of the files it wrote.
Formats are in `07-testing-and-validation.md`.
