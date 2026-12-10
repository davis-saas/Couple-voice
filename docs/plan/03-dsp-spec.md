# 03. Signal processing and analysis specification

Everything here lives in `cv-core` unless stated. All constants are defaults in one module,
`cv_core::consts`, and each has the name given in the tables.

The gate design was checked in a numeric simulation before this was written. Results and the
reasons for the default values are in `appendix-b-simulation.md`.

## 1. Conventions

| Item | Value |
|---|---|
| Sample rate | 48 000 Hz |
| Channels | Mono |
| Sample type | `f32`, full scale is ±1.0 |
| Frame | 480 samples, 10 ms |
| Time | `u64` microseconds on a monotonic clock supplied by the caller |
| Level of a frame | `10 * log10(mean(x²) + 1e-12)` dBFS. A full-scale sine is -3.01. Digital silence is -120 |
| Peak of a frame | `20 * log10(max(abs(x)) + 1e-6)` dBFS |
| Percentile | Linear interpolation between closest ranks, the same as `numpy.percentile` default |
| dB values in messages | Signed 16-bit hundredths of a dB (`cdb`), clamped to -12000..=0 |

## 2. Building blocks

### 2.1 High-pass filter

Second-order Butterworth high-pass at 100 Hz, transposed direct form II, `f64` state.

```
w0 = 2π·100/48000,  α = sin(w0) / (2·0.70710678)
b0 = b2 = (1 + cos w0) / 2 / (1 + α)      = 0.9907866979
b1 = -(1 + cos w0) / (1 + α)              = -1.9815733959
a1 = -2 cos w0 / (1 + α)                  = -1.9814885091
a2 = (1 - α) / (1 + α)                    = 0.9816582826
```

Expected gain: -24.10 dB at 25 Hz, -12.30 dB at 50 Hz, -3.01 dB at 100 Hz, -0.26 dB at 200 Hz,
0.00 dB at 1 kHz. Tests allow ±0.1 dB.

### 2.2 Noise suppression wrapper

`Rnnoise` wraps `nnnoiseless::DenoiseState`:

1. Multiply the 480 input samples by 32768.
2. Call `process_frame(output, input)`. The return value is the voice probability.
3. Divide the output by 32768.

Its output lags the input by exactly 480 samples. The first output frame after creation or reset
contains fade-in artefacts; the wrapper zeroes it. Measured cost is about 45 µs per frame.

`DelayOnly` delays by 480 samples, changes nothing and returns probability 1.0. Simulation tests
use it so their results do not depend on the neural network.

### 2.3 Levels of one frame

Computed for every captured frame:

| Name | From | Used for |
|---|---|---|
| `peak_db` | Input before any filter | Clipping |
| `raw_db` | After the high-pass filter | Gain advice, Discord advice, display |
| `det_db` | After the high-pass filter and RNNoise | Every gate decision, calibration, level reports |
| `vad` | RNNoise voice probability | Display and traces only in version 1 |
| `clipped` | `peak_db >= -0.1` | Advice, report flag |

### 2.4 Normalising for the Windows input volume

Changing the Windows input volume changes every level from that microphone. To keep a calibration
valid, levels are shifted back to the volume that was set when the calibration ran:

```
norm_offset_db = endpoint_level_db_now - endpoint_level_db_at_calibration     (0 with no profile)
L_raw = raw_db - norm_offset_db
L_det = det_db - norm_offset_db
```

`L_raw` and `L_det` are what the gate uses and what goes into level reports. The controller reads
the endpoint volume once a second and sends a new `norm_offset_db` when it changes. If the
absolute offset exceeds 6 dB, the app suggests a new calibration.

### 2.5 Running maximum

`running_max(x, n)[k] = max(x[k-n+1 ..= k])`, using fewer values at the start.

## 3. Calibration

### 3.1 Steps

The PC that starts calibration is the host. Its user is A; the other is B.

| # | ID | Who talks | Length | On-screen instruction for the talker |
|---|---|---|---|---|
| 1 | `silence` | Nobody | 5 s | "Stay quiet." |
| 2 | `a_normal` | A | 10 s | "Read the text aloud in your normal gaming voice." |
| 3 | `a_loud` | A | 6 s | "Now loud, as in an exciting moment." |
| 4 | `b_normal` | B | 10 s | Same as step 2 |
| 5 | `b_loud` | B | 6 s | Same as step 3 |

A 3-second countdown precedes each step. The first and last 300 ms of each step are left out of
the analysis. Both PCs stay in Monitor or Process mode throughout, so level reports flow both ways.

The lengths are the defaults of `CalTiming { countdown_ms: 3000, silence_ms: 5000, normal_ms: 10000,
loud_ms: 6000 }`. The host sends them in `cal_start`. Only tests use other values.

During each step each PC keeps, per frame: `L_raw`, `L_det`, `peak_db`, `vad`, and `E`, the partner
envelope exactly as the engine computes it from the reports that have arrived (section 4.1). No
clock synchronisation is needed, because each PC only compares its own microphone with the reports
it received.

### 3.2 Analysis of the silence step

For both `raw` and `det`: `n50`, `n90`, `n99` = 50th, 90th and 99th percentile of the frame levels.

Checks:

| Condition | Result |
|---|---|
| `n99_raw - n50_raw > 15` | Fail `CAL_NOT_SILENT`: "There was a noise during the quiet step." |
| `n90_raw > -35` | Warning `CAL_NOISY_ROOM`. The step still passes |

### 3.3 Analysis for the talker

For a step where this PC's user talks:

```
ref     = percentile(L_det, 95)
active  = L_det >= max(n90_det + 10, ref - 25)
```

Over active frames, for both `raw` and `det`: `p10`, `p50`, `p90`, and

```
peak_p10 = percentile(running_max(L, 20)[active], 10)     # 20 frames = the gate hold time
```

`peak_p10` is the level that own speech reaches at least once in almost every 200 ms. A gate with a
200 ms hold stays open on speech as long as its threshold is below this value. Also stored:
`max_peak_db` (highest `peak_db`), `clipped_frames`, `active_seconds`.

Checks:

| Condition | Result |
|---|---|
| `active_seconds < 3.0` (normal) or `< 2.0` (loud) | Fail `CAL_TOO_QUIET`: "We could not hear enough speech." |
| `clipped_frames > 0` | Warning `CAL_CLIPPED` |
| Loud step: `p50_det(loud) < p50_det(normal) + 3` | Warning `CAL_LOUD_NOT_LOUDER` |

### 3.4 Analysis for the listener

For a step where the partner talks:

```
talk   = E >= max(percentile(E, 95) - 25, -70)
valid  = talk and L_det >= n90_det + 6
delta  = L_det - E                      # per frame
```

Over `talk` frames, for both `raw` and `det`: bleed `p50`, `p90`, `p95`.

Coupling, over `valid` frames of the normal and loud steps together:

```
if count(valid) >= 50:
    measurable = true
    c_p50, c_p90, c_p95, c_p98 = percentiles of delta
else:
    measurable = false                  # bleed is below this microphone's noise floor
    c_p50 = c_p90 = c_p95 = c_p98 = n99_det - percentile(E[talk] of the loud step, 95)
```

Checks:

| Condition | Result |
|---|---|
| `count(talk) < 200` | Fail `CAL_NO_PARTNER_SIGNAL`: "We received no speech level from your partner." |
| `percentile(delta[talk], 95) > -3` | Fail `CAL_LISTENER_NOT_SILENT`: "It looks like both of you made sound." The user may retry or continue |

### 3.5 Report lag

How late the partner's reports arrive compared with the bleed they describe. For each listener
step build `r[k]` = the highest report level that arrived during frame `k` (or the previous value
if none arrived). Convert `L_det` and `r` to linear power, subtract the means, and compute the
normalised cross-correlation for lags -5 to +10 frames. `lag_frames` is the lag with the highest
value, positive when reports arrive after the bleed. `lag_ms = 10 * lag_frames`. Use the median
over the listener steps.

```
w_ms = clamp(10 * (lag_frames + 1), 20, 60)
```

If `lag_ms > 40`, add advice `A-LINK-SLOW`.

### 3.6 Derived values for one microphone

"Own" values come from this PC's talker steps, "bleed" and coupling from its listener steps.

```
sep_worst = own.normal.det.peak_p10 - bleed.loud.det.p95
sep_typ   = own.normal.det.p50      - bleed.normal.det.p90

t_noise   = n99_det + 6

lo = bleed.loud.det.p95 + 3
hi = own.normal.det.peak_p10 - 3
t_static  = max(n99_det + 3,  hi            if lo > hi          # not separable: favour own voice
                              clamp((lo + hi) / 2, lo, hi) otherwise)
t_block   = max(t_static, lo)                                    # used by the "block partner" policy

out_gain_db = clamp(-24 - own.normal.det.p50, -12, 18)
```

The same formulas with `raw` values give `sep_worst_raw`, `sep_typ_raw` and `t_static_raw`, which
are used only for advice about plain thresholds such as Discord's.

### 3.7 Verdict

From `sep_worst`:

| Band | Range | Meaning shown to the user |
|---|---|---|
| `excellent` | 18 dB or more | A plain threshold is enough |
| `good` | 8 to 18 dB | Clean with the partner-aware gate. A plain threshold lets some of the partner through |
| `workable` | -3 to 8 dB | Only the partner-aware gate separates you. Expect some cut-outs when you both talk |
| `poor` | Below -3 dB | Too much bleed. Change the microphone position first |

These limits come from simulation. They are revised after H0b with real traces.

### 3.8 Profile

Stored as JSON. `me` and `partner` have the same shape; each PC computes its own half and receives
the other half in `cal_summary`.

```json
{
  "schema": 1,
  "created_utc": "2026-12-10T18:30:00Z",
  "app_version": "0.1.0",
  "me": {
    "instance_id": "5cefea7440d1f2b0",
    "mic": { "id_hash": "a1b2c3d4", "name": "Microphone (fifine Microphone)" },
    "endpoint_level_db": -6.0,
    "noise": { "raw": { "n50": -71.2, "n90": -69.8, "n99": -66.0 }, "det": { "n50": -88.0, "n90": -85.1, "n99": -80.4 } },
    "own": {
      "normal": { "raw": { "p10": -41.0, "p50": -29.5, "p90": -22.0, "peak_p10": -27.9 }, "det": { "p10": -42.0, "p50": -30.1, "p90": -22.4, "peak_p10": -28.3 }, "max_peak_db": -7.5, "clipped_frames": 0, "active_seconds": 7.4 },
      "loud": { "...": "same shape" }
    },
    "bleed": {
      "normal": { "raw": { "p50": -55.0, "p90": -49.0, "p95": -47.5 }, "det": { "p50": -56.0, "p90": -50.0, "p95": -48.6 } },
      "loud": { "...": "same shape" }
    },
    "coupling": { "measurable": true, "valid_frames": 812, "c_p50": -26.0, "c_p90": -22.9, "c_p95": -22.0, "c_p98": -21.1 },
    "lag_ms": 10,
    "derived": { "sep_worst": 12.4, "sep_typ": 19.9, "sep_worst_raw": 11.8, "sep_typ_raw": 19.5, "verdict": "good", "t_noise": -74.4, "t_static": -38.5, "t_block": -38.5, "t_static_raw": -37.9, "w_ms": 20, "out_gain_db": 6.1 },
    "warnings": ["CAL_NOISY_ROOM"]
  },
  "partner": { "...": "same shape" }
}
```

## 4. Engine

### 4.1 Partner envelope

State: a window of `(arrival, level_db)` pairs with fixed capacity 64, the current value `cur`
(start -120), `last_seq`, `last_arrival`.

On each report (`push_report(arrival, report)`):

1. Add `(arrival, report.det_cdb / 100)`.
2. If `report.seq != last_seq + 1` (something was lost), also add `(arrival, report.prev_max_det_cdb / 100)`.
3. If `report.seq` is newer than `last_seq` (wrapping comparison), set `last_seq`.
4. Set `last_arrival = arrival`. If the report's `clipped` flag is set, set
   `clip_until = arrival + 500 ms`.

Once per frame (`value(now)`):

```
drop entries with arrival <= now - H
m   = max level in the window, or -120 if empty
cur = max(m, cur - E_RELEASE_DB_PER_S / 100)
E   = cur
P   = E + c_hi + (6 if now < clip_until else 0)          # predicted bleed at my microphone
link_ok = (now - last_arrival) <= STALE_MS * 1000
```

If the window is full, replace the entry with the lowest level.

### 4.2 Gate decision

Run once per frame, for the frame that is leaving the delay line. `L` is that frame's `L_det`.
`P` and `link_ok` are the values now, not from when the frame was captured: this is what gives the
partner's reports `W` milliseconds to arrive.

```
if not gate_enabled:            open = true; return

partner_mode = partner_aware and calibrated and link_ok
if partner_mode:
    t_open = max(t_noise, P + m_open)
    t_keep = max(t_noise - hyst, P + m_keep)
    partner_active = (P + m_keep) > (t_noise - hyst)
else:
    t_open = t_static
    t_keep = t_static - hyst
    partner_active = false

hold_len = hold_partner_frames if partner_active else hold_frames

if not open:
    if L >= t_open:
        open = true;  hold = hold_len
else:
    if L >= t_keep:
        hold = hold_len
    else:
        if partner_active:  hold = min(hold, hold_partner_frames)
        hold -= 1
        if hold < 0:  open = false
```

Why the hold is short while the partner is talking: with the normal 200 ms hold, the gate would
stay open on the partner's voice after each of your own words. With 40 ms, your words still pass
and the gaps between them close.

The closed reason, for display: `Noise` if `L < t_noise`, `Partner` if `partner_mode` and
`L < P + m_open`, otherwise `Threshold`.

### 4.3 Gain, output gain, limiter

- Target gain is 1.0 when open and `floor` when closed, where `floor = 0` if `range_db <= -80`,
  otherwise `10^(range_db/20)`.
- The gain moves towards the target linearly per sample: `1 / (attack_ms * 48)` per sample upwards,
  `1 / (release_ms * 48)` downwards. While `partner_active`, use `release_partner_ms`.
- Then multiply by `10^(out_gain_db/20)`.
- Limiter: per sample, `g_l = min(1, 0.891 / abs(y))`; the applied limiter gain falls to `g_l`
  instantly and recovers with a 50 ms time constant. Ceiling 0.891 is -1 dBFS.
- An output frame is `silent` when every sample is exactly 0.0 or its peak is below -70 dBFS.

### 4.4 One frame, in order

`Engine::process(now, input, output)`:

1. Take new parameters if any were set.
2. `peak_db` from `input`. High-pass `input` → `hp`. `raw_db` from `hp`.
3. Noise suppressor on `hp` → `ns` and `vad`. `det_db` from `ns`.
4. Normalise: `L_raw`, `L_det` (section 2.4).
5. Audio for the delay line: `ns` when `ns_enabled`, otherwise `hp` delayed by 480 samples.
6. Push that audio frame and `L_det` into the delay line of `w_ms / 10` frames.
7. `E`, `P`, `link_ok` from the envelope (4.1).
8. Pop the oldest frame from the delay line. Until the line has filled, the output is zeros.
9. Gate decision (4.2), gain, output gain, limiter (4.3) → `output`.
   In `bypass`, steps 5 to 9 are replaced by: `output = input` delayed by the same total delay.
10. Build the level report: `seq` (counts frames), `t_ms`, `det_cdb` and `raw_cdb` from `L_det`
    and `L_raw`, `prev_max_det_cdb` = highest `L_det` of the previous 4 frames, `vad`, flags.
11. Fill `Telemetry`.

Algorithmic delay = 480 samples (RNNoise) + `w_ms`. With defaults that is 30 ms.

### 4.5 Parameters

`EngineParams` is `Copy`. Defaults:

| Field | Constant | Default | Range | Notes |
|---|---|---|---|---|
| `bypass` | | false | | |
| `ns_enabled` | | true | | |
| `gate_enabled` | | true | | |
| `partner_aware` | | true | | Needs `calibrated` and a live link |
| `calibrated` | | false | | Set from the profile |
| `t_noise_db` | `T_NOISE_DEFAULT` | -50 | -90..-20 | From profile when calibrated |
| `t_static_db` | `T_STATIC_DEFAULT` | -45 | -90..-10 | From profile: `t_static` or `t_block` by stale policy |
| `c_hi_db` | | 0 | -60..0 | From profile by preset |
| `m_open_db` | `M_OPEN` | 4 | 0..12 | By preset |
| `m_keep_db` | `M_KEEP` | 2 | 0..12 | By preset |
| `hyst_db` | `HYST` | 4 | 0..12 | |
| `hold_ms` | `HOLD_MS` | 200 | 0..1000 | |
| `hold_partner_ms` | `HOLD_PARTNER_MS` | 40 | 0..500 | |
| `attack_ms` | `ATTACK_MS` | 3 | 1..50 | |
| `release_ms` | `RELEASE_MS` | 80 | 10..500 | |
| `release_partner_ms` | `RELEASE_PARTNER_MS` | 30 | 10..500 | |
| `range_db` | `RANGE_DB` | -80 | -80..0 | -80 means full silence |
| `w_ms` | `W_MS` | 20 | 10..60, steps of 10 | From profile |
| `h_ms` | `H_MS` | 150 | 50..400 | Envelope hold window |
| `e_release_db_s` | `E_RELEASE_DB_PER_S` | 60 | 20..200 | |
| `stale_ms` | `STALE_MS` | 100 | 50..1000 | |
| `out_gain_db` | | 0 | -12..18 | From profile |
| `norm_offset_db` | | 0 | | Section 2.4 |

Presets set three fields:

| Preset | `c_hi_db` | `m_open_db` | `m_keep_db` | Simulated effect at -12 dB coupling |
|---|---|---|---|---|
| Strict (default) | `c_p98` | 4 | 2 | No bleed frames passed; 92% of own speech energy passes while both talk |
| Balanced | `c_p95` | 3 | 1 | Between the two |
| Relaxed | `c_p90` | 2 | 0 | 0.7% of bleed frames passed; 98% of own speech energy passes while both talk |

Stale policy (a setting in the controller, not in the engine): `keep_voice` (default) passes
`t_static`; `block_partner` passes `t_block`.

### 4.6 Level report

18 bytes, little-endian. Encoded and decoded by hand in `cv_core::report`, no serialisation crate.

| Offset | Type | Field | Notes |
|---|---|---|---|
| 0 | `u8` | `kind` | Always 1 |
| 1 | `u8` | `flags` | bit 0 clipped, bit 1 gate open, bit 2 Process mode, bit 3 bypass; others 0 |
| 2 | `u32` | `seq` | Frame counter, wraps |
| 6 | `u32` | `t_ms` | Sender's milliseconds since its engine started, wraps |
| 10 | `i16` | `det_cdb` | `L_det * 100` |
| 12 | `i16` | `raw_cdb` | `L_raw * 100` |
| 14 | `i16` | `prev_max_det_cdb` | Highest `L_det` of the previous 4 frames, × 100 |
| 16 | `u8` | `vad` | Probability × 255 |
| 17 | `u8` | reserved | 0 |

A receiver ignores datagrams whose first byte is not 1 or whose length is under 18, and ignores
bytes after the 18th.

### 4.7 Telemetry

`Telemetry` is `Copy` and produced every frame: `frame`, `raw_db`, `det_db`, `peak_db`, `vad`,
`e_db`, `p_db`, `t_open_db`, `gate` (closed, open, hold), `reason` (none, noise, partner,
threshold, bypass), `gain`, `partner_mode`, `link_ok`, `reports_in` (count since the last frame),
`clipped`.

`EngineCounters`: `frames`, `opens`, `frames_open`, `frames_closed_noise`,
`frames_closed_partner`, `frames_closed_threshold`, `reports_received`, `reports_lost` (from
sequence gaps), `stale_events`, `late_raises`.

`late_raises` counts a specific symptom of a slow link: the gate opened on a frame, and within the
next 50 ms `P` rose so far that the same frame would not have opened it. More than 5 per minute
triggers advice to raise `w_ms`.

## 5. Output queue (drift buffer)

The microphone and the virtual cable run on different clocks. Over minutes one produces slightly
more samples than the other consumes. The queue between the capture and render threads absorbs
this by dropping or inserting whole silent frames, which is inaudible, and only splices audible
sound as a last resort.

`OutFrame { samples: [f32; 480], silent: bool }` in an `rtrb` ring of capacity 8. The capture side
only pushes. All decisions are on the render side, in `OutputQueue::fill(out: &mut [f32])`, which
keeps a current frame and a read position. When it needs the next frame, with `q` frames waiting
and `target = out_queue_frames` (default 2):

| State or condition, checked in this order | Action | Counter |
|---|---|---|
| Priming and `q < target` | Emit a zero frame | |
| Priming and `q >= target` | Leave priming, continue below | |
| `q == 0` | Emit a zero frame, enter priming | `underruns` if the previous frame was not silent |
| `q >= 5` | Pop and discard one frame, pop the next, crossfade its first 240 samples from the discarded frame | `overrun_splices` |
| `q >= target + 1`, next frame silent, previous frame silent | Pop and discard the next frame, then pop normally | `silent_drops` |
| `q <= target - 1`, next frame silent, previous frame silent | Emit a zero frame without popping | `silent_inserts` |
| Otherwise | Pop | |

Crossfade: `out[i] = discarded[i] * (1 - i/240) + next[i] * (i/240)` for `i` in 0..240.

A push onto a full ring drops the new frame and counts `overruns`.

Expected behaviour at 100 ppm drift: one silent drop or insert every 100 seconds, no audible
event. `underruns`, `overruns` and `overrun_splices` should stay at 0 in normal use and are shown
in diagnostics.

## 6. Advice rules

`cv_core::advice::advise(profile, context) -> Vec<Advice>`. Rules are evaluated in this order and
the list is returned in this order. `context` holds what is known outside the profile: whether
VB-CABLE is present, whether the mic chain is on, the current endpoint volume range.

Each `Advice` has `id`, `severity` (`important`, `suggested`, `info`), `values` (the numbers used
in the text) and an optional `action`. Text templates are in `05-app-and-ui-spec.md`.

| ID | Condition | Severity | Values | Action |
|---|---|---|---|---|
| `A-CLIP` | `max_peak_db >= -1` in any own step | important | `reduce_db = clamp(max_peak_db + 6, 3, 12)` | `ChangeInputVolumeDb(-reduce_db)` |
| `A-GAIN-LOW` | No `A-CLIP`, and `own.normal.raw.p50 < -36` | suggested | `raise_db = min(-26 - p50, max_db - level_db, -6 - own.loud.max_peak_db)`, only if `raise_db >= 2` | `ChangeInputVolumeDb(+raise_db)` |
| `A-GAIN-HIGH` | No `A-CLIP`, and `own.loud.raw.p90 > -9` | suggested | `reduce_db = own.loud.raw.p90 + 12` | `ChangeInputVolumeDb(-reduce_db)` |
| `A-NOISE` | `noise.raw.n90 > -50` | info | `n90` | |
| `A-PLACE` | Verdict `good`, `workable` or `poor` | important for `workable` and `poor`, suggested for `good` | `need_db = 18 - sep_worst`, `factor = 10^(need_db/20)` | |
| `A-AIM` | Same as `A-PLACE` | Same | | |
| `A-HEADSET` | Verdict `poor` | suggested | | |
| `A-USE-CHAIN` | Verdict `good` or `workable`, mic chain off | important | | `OpenMicChain` |
| `A-PLAIN-THRESHOLD` | Verdict `excellent`, mic chain off | info | `t_static_raw` | |
| `A-LINK-SLOW` | `lag_ms > 40` | suggested | `lag_ms`, `w_ms` | |
| `A-MUTE-EACH-OTHER` | Always | info | | |
| `A-DISCORD-CHAIN` | Mic chain on | info | | |
| `A-RECALIBRATE` | Any rule with an action was returned | info | | `StartCalibration` |

Gain changes do not change separation. They only keep levels healthy. The text for `A-PLACE` says
so, because users expect "turn it down" to help.

**Solo check.** `advise_solo(noise, own_normal, context)` serves the check that needs no partner
(`cv-probe solo` and the app's "Check my microphone"). It measures a quiet step and a normal talking
step, analysed as in 3.2 and 3.3, and applies only `A-CLIP`, `A-GAIN-LOW`, `A-GAIN-HIGH` and
`A-NOISE`, using the normal step wherever a rule names the loud step.

## 7. Call check (milestone M9)

Purpose: find out whether A's voice really comes back out of the call through B's microphone,
after everything Discord and the mic chain do.

Setup: A and B alone in one voice channel, not muted to each other. A talks for 8 seconds, B is
silent. A's PC captures its own microphone and, by loopback, the playback device Discord uses.

Analysis on A's PC:

1. `x[k]` = `L_det` of A's microphone as linear power; `y[k]` = level of the loopback after the
   same high-pass filter, as linear power. Remove the means.
2. Normalised cross-correlation for lags 0 to 100 frames (0 to 1 second).
3. `rho` = the highest value, `lag` = where it is, `base` = the median of all values.
4. Echo is present when `rho >= 0.5` and `rho - base >= 0.25`.
5. If present: `echo_level_db` = median of `10*log10(y[k+lag])` over A's active frames, and
   `echo_delay_ms = 10 * lag`.

Result: `pass` (no echo), `fail` with level and delay, or `no_speech` when A's microphone had
less than 2 seconds of active frames (active as in 3.3; without a profile, -60 dBFS stands in for
`n90_det + 10`). Then the roles swap.

Loopback captures everything the PC plays. The instructions tell the user to pause game sound for
the half minute the check takes. The loopback device is the Windows default playback device unless
the user picks another on the Call check screen.

## 8. Latency test (milestone M7)

Purpose: measure the delay the mic chain adds.

The app captures "CABLE Output" (the recording side of the virtual cable) while the chain runs with
the gate forced open. The user says a few words for 3 seconds. Compute 1 ms RMS envelopes (48
samples) of the microphone input and of the cable capture, cross-correlate for lags 0 to 300 ms,
and report the lag of the maximum as "about N ms". The second capture adds its own few
milliseconds, so the figure is an upper estimate.

## 9. Trace format

`.cvtrace` is JSON Lines. It holds levels, never audio.

Line 1, header:

```json
{"kind":"cvtrace","v":1,"frame_ms":10,"started_utc":"2026-12-10T18:30:00Z","app_version":"0.1.0","mic":"Microphone (fifine Microphone)","partner":"5cefea7440d1f2b0","params":{"...":"EngineParams"},"profile_derived":{"...":"or null"}}
```

Every further line is one frame, as an array:

```json
[frame, raw_cdb, det_cdb, peak_cdb, vad255, e_cdb, gate, [[arrival_offset_us, seq, det_cdb, prev_max_det_cdb, flags], ...]]
```

`arrival_offset_us` is relative to the start of this frame. `e_cdb` and `gate` are what the engine
decided live; a replay recomputes them. Markers such as `{"mark":"a_normal_begin"}` may appear
between frames.

`cv_core::trace::replay(trace, params) -> ReplayResult` feeds the recorded own levels and partner
reports through the envelope and gate logic and returns the same counters as the engine. This is
how gate constants are tuned on real data without any audio.

## 10. Test vectors

| What | Input | Expected |
|---|---|---|
| Level | 1 kHz sine, amplitude 0.5 | -9.03 dBFS ±0.01 |
| Level | Zeros | -120.0 |
| High-pass | Section 2.1 gains | ±0.1 dB |
| RNNoise wrapper | Any signal | Output delayed 480 samples; zeros in give zeros out |
| Report encoding | kind 1, flags 0x02, seq 1234, t_ms 567890, det -2650, raw -2410, prev_max -2300, vad 200 | `0102d204000052aa0800a6f596f604f7c800` |
| Envelope | Reports at -30 every 10 ms for 1 s, then none | -30 for 150 ms after the last, then falling 0.6 dB per frame |
| Envelope | One report lost, its level was -20, others -40, next report has `prev_max` -20 | E reaches -20 when the next report arrives |
| Gate, static | `t_static` -40, `hold_ms` 200. L = -30 on frames 1 to 5, then -60 | Open on frames 1 to 25 (5 frames of speech, then 20 frames of hold). Closed from frame 26 |
| Gate, partner | `t_noise` -70, `c_hi` -20, E = -20 (so P = -40, `t_open` -36, `t_keep` -38), L = -38 on every frame | Never opens |
| Gate, partner | Same, `hold_partner_ms` 40. L = -35 on frames 1 to 3, then -39 | Open on frames 1 to 7 (3 frames of speech, then 4 frames of the short hold, because -39 is below `t_keep`). Closed from frame 8 |
| Gate, partner hold | Gate open with 20 frames of hold left, then the partner becomes active and L drops below `t_keep` | Closed on the 5th frame after the drop: the hold is cut to `hold_partner_ms` |
| Gate, long sequence | `reference/gate_vector.json`: 6000 frames of levels and envelope from the reference simulation, with the expected open or closed state per frame for the partner-aware and the static gate | Every frame matches. The file's levels are hundredths of a dB and avoid ties, so `f32` rounding cannot change a decision |
| Output queue | Render 100 ppm slow for 10 simulated minutes, gate closed half the time | `silent_drops` about 6, no splices, no underruns |
