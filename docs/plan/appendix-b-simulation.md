# Appendix B: the design simulation

Before the specifications were written, the gate design was tried in a numeric model. The model is
`reference/gate_sim.py` (Python 3 with numpy). It was first run on 2026-12-10, then corrected and
run again on 2026-12-17. This appendix records what
it models, what came out, and what it cannot tell us.

It is a model, not a measurement. No real microphone, room or voice was involved. H0b and H1
replace its assumptions with real data.

## What is modelled

- **Two talkers.** Synthetic speech: utterances of 0.8 to 4 seconds made of syllables of 120 to
  280 ms, with pitch harmonics shaped by three formant-like peaks, 20% unvoiced syllables, level
  varying by a few dB between syllables and utterances. Each talks about 35% of the time,
  independently, so overlaps happen naturally. One talker has random 2-second bursts 8 dB louder.
- **The room.** Each voice reaches the other microphone through an impulse response: a direct
  path after 5 ms plus an exponentially decaying tail (reverberation time 0.4 s, tail 3 dB
  stronger than the direct path). The whole response is scaled to the chosen coupling.
- **Microphone noise** at -68 dBFS.
- **Levels** per 10 ms after a 100 Hz high-pass. RNNoise is not in the model.
- **The link.** Each level report arrives after a fixed delay plus exponential jitter, or is lost.
- **Calibration** as specified: silence, own speech, partner normal, partner loud (8 dB louder).
  Thresholds and the coupling percentile come from it. Frames are paired with the envelope one
  wait time later, as the gate does.
- **The gate** exactly as in the DSP specification section 4.2.

## A correction, 2026-12-17

The first run of this model (2026-12-10) had a mistake: the "loud" calibration step was no louder
than the normal one, because the speech generator scaled its whole output back to the normal
level. An independent review of this plan found it. The effect was that the plain threshold was
placed too low and looked worse than it is, and that the worst-case separation came out 8 dB too
high. The partner-aware gate does not use the loud step for its decisions, so its results did not
change. Everything below is from the corrected model. The verdict limits were derived again
(decision D30).

The mistaken run is still useful as an experiment: it shows what happens when the loud step is
skipped. Its plain threshold leaked 2.9% of bleed-only frames at -35 dB coupling and 4.0% at
-30 dB, where the corrected one leaks none. The loud step is what makes a plain threshold safe.

## Columns

| Column | Meaning |
|---|---|
| `coupl` | Configured coupling in dB |
| `C_p50`, `C_hi` | Measured coupling against the envelope: median and the percentile used (98th unless stated) |
| `sepW`, `sepT` | `sep_worst` and `sep_typ` in dB |
| `leak%fr` | Share of bleed-only frames with the gate open |
| `bleed_dB` | Bleed energy passed while the user is not speaking, including hold tails, relative to all bleed energy in those frames |
| `solo%` | Own-speech frames passed while the partner is not audible |
| `dt%`, `dtE%` | Own-speech frames, and own-speech energy, passed while the partner is audible |
| `allE%` | Own-speech energy passed overall |

## Results: coupling sweep

Link 8 ± 3 ms, no loss, `w_ms` 20, Strict preset. Mean of two seeds, 180 seconds each.

| coupl | C_p50 | C_hi | sepW | sepT | Gate | leak%fr | bleed_dB | solo% | dt% | dtE% | allE% |
|---|---|---|---|---|---|---|---|---|---|---|---|
| -35 | -37.4 | -34.1 | 15.7 | 28.6 | static | 0.00 | -8.7 | 98.9 | 99.7 | 100.0 | 100.0 |
| -35 | | | | | partner-aware | 0.05 | -11.6 | 100.0 | 99.9 | 100.0 | 100.0 |
| -30 | -33.5 | -29.4 | 10.7 | 23.9 | static | 0.00 | -8.8 | 97.5 | 99.0 | 100.0 | 99.9 |
| -30 | | | | | partner-aware | 0.03 | -12.0 | 100.0 | 99.3 | 100.0 | 100.0 |
| -25 | -29.1 | -24.5 | 5.7 | 19.0 | static | 2.42 | -4.9 | 95.5 | 97.9 | 99.9 | 99.8 |
| -25 | | | | | partner-aware | 0.00 | -12.3 | 100.0 | 97.5 | 99.8 | 99.9 |
| -18 | -22.8 | -17.6 | -1.3 | 12.1 | static | 11.33 | -2.1 | 95.7 | 97.7 | 99.9 | 99.8 |
| -18 | | | | | partner-aware | 0.00 | -13.6 | 99.9 | 91.7 | 98.6 | 99.4 |
| -12 | -17.2 | -11.6 | -7.3 | 6.1 | static | 43.30 | -0.6 | 95.8 | 98.6 | 100.0 | 99.9 |
| -12 | | | | | partner-aware | 0.00 | -16.6 | 98.7 | 73.8 | 91.7 | 96.4 |
| -8 | -13.4 | -7.6 | -11.3 | 2.1 | static | 77.83 | -0.1 | 95.8 | 98.8 | 100.0 | 99.9 |
| -8 | | | | | partner-aware | 0.00 | -20.3 | 94.2 | 58.0 | 82.6 | 92.0 |
| -5 | -10.6 | -4.7 | -14.3 | -0.9 | static | 88.58 | -0.0 | 95.7 | 99.3 | 100.0 | 99.9 |
| -5 | | | | | partner-aware | 0.00 | -24.7 | 83.3 | 39.4 | 62.9 | 81.6 |

## Results: where the verdict limits come from

The same sweep in smaller steps (`gate_sim.py fine`). "Window" is the room for a plain threshold:
3 dB under the user's quieter words minus 3 dB over the partner's loudest bleed.

| coupl | sepW | sepT | Window | Static leak%fr | Static allE% | Partner-aware dtE% | Partner-aware allE% |
|---|---|---|---|---|---|---|---|
| -35 | 15.7 | 28.6 | 9.7 | 0.00 | 100.0 | 100.0 | 100.0 |
| -32 | 12.7 | 25.9 | 6.7 | 0.00 | 100.0 | 100.0 | 100.0 |
| -30 | 10.7 | 23.9 | 4.7 | 0.00 | 99.9 | 100.0 | 100.0 |
| -29 | 9.7 | 23.0 | 3.7 | 0.00 | 99.9 | 100.0 | 100.0 |
| -28 | 8.7 | 22.0 | 2.7 | 1.72 | 99.9 | 100.0 | 100.0 |
| -27 | 7.7 | 21.0 | 1.7 | 1.64 | 99.9 | 99.9 | 100.0 |
| -26 | 6.7 | 20.0 | 0.7 | 1.68 | 99.9 | 99.9 | 100.0 |
| -25 | 5.7 | 19.0 | -0.3 | 2.42 | 99.8 | 99.8 | 99.9 |
| -22 | 2.7 | 16.1 | -3.3 | 4.74 | 99.8 | 99.7 | 99.9 |
| -20 | 0.7 | 14.1 | -5.3 | 6.90 | 99.8 | 99.3 | 99.7 |
| -18 | -1.3 | 12.1 | -7.3 | 11.33 | 99.8 | 98.6 | 99.4 |
| -16 | -3.3 | 10.1 | -9.3 | 15.15 | 99.9 | 97.0 | 98.7 |
| -14 | -5.3 | 8.1 | -11.3 | 30.31 | 99.9 | 95.0 | 97.8 |
| -12 | -7.3 | 6.1 | -13.3 | 43.30 | 99.9 | 91.7 | 96.4 |
| -10 | -9.3 | 4.1 | -15.3 | 57.96 | 99.9 | 88.0 | 94.6 |
| -8 | -11.3 | 2.1 | -17.3 | 77.83 | 99.9 | 82.6 | 92.0 |
| -7 | -12.3 | 1.1 | -18.3 | 82.28 | 99.9 | 79.4 | 90.3 |
| -6 | -13.3 | 0.1 | -19.3 | 85.45 | 99.9 | 73.3 | 87.0 |
| -5 | -14.3 | -0.9 | -20.3 | 88.58 | 99.9 | 62.9 | 81.6 |

In this model `sepT` is always 13.4 dB above `sepW`, because the loud step is exactly 8 dB louder
and both talkers have the same spread of levels. Real people differ, which is why the verdict uses
both numbers.

## Results: parameter sweep at -12 dB coupling

Partner-aware gate. Only the named value differs from the defaults.

| Variant | leak%fr | bleed_dB | solo% | dt% | dtE% | allE% |
|---|---|---|---|---|---|---|
| Defaults (98th percentile, margins 4 and 2) | 0.00 | -16.6 | 98.7 | 73.8 | 91.7 | 96.4 |
| Margins 2 and 0 | 0.00 | -14.1 | 99.5 | 83.7 | 95.9 | 98.2 |
| Margins 6 and 3 | 0.00 | -17.3 | 98.0 | 66.1 | 87.8 | 94.7 |
| 95th percentile | 0.00 | -15.6 | 98.9 | 76.7 | 92.7 | 96.8 |
| 90th percentile | 0.00 | -15.0 | 99.1 | 81.4 | 94.4 | 97.6 |
| 90th percentile, margins 2 and 0 (Relaxed) | 0.96 | -10.9 | 99.7 | 89.7 | 97.8 | 99.1 |
| 50th percentile | 38.91 | -1.9 | 99.8 | 95.7 | 99.2 | 99.6 |
| Partner hold 0 ms | 0.00 | -150.0 | 97.1 | 64.5 | 89.0 | 95.2 |
| Partner hold 80 ms | 0.00 | -12.1 | 99.4 | 78.8 | 92.6 | 96.8 |
| Partner hold 200 ms | 0.00 | -9.5 | 99.6 | 90.4 | 95.6 | 98.1 |
| Envelope window 80 ms | 0.00 | -16.3 | 99.7 | 79.7 | 94.5 | 97.6 |
| Envelope window 250 ms | 0.00 | -16.5 | 97.5 | 69.6 | 89.4 | 95.3 |

## Results: the link, at -12 dB coupling

| Link (delay ± jitter, loss) | `w_ms` | C_hi | leak%fr | dtE% | allE% |
|---|---|---|---|---|---|
| 2 ± 1 ms | 10 | -11.6 | 0.00 | 91.7 | 96.4 |
| 8 ± 3 ms | 20 | -11.6 | 0.00 | 91.7 | 96.4 |
| 8 ± 3 ms, 5% loss | 20 | -11.6 | 0.00 | 91.8 | 96.4 |
| 15 ± 10 ms, 2% loss | 20 | -11.4 | 0.98 | 91.2 | 96.1 |
| 15 ± 10 ms, 2% loss | 30 | -11.5 | 0.32 | 91.6 | 96.3 |
| 30 ± 15 ms, 5% loss | 20 | -9.7 | 3.60 | 87.8 | 94.6 |
| 30 ± 15 ms, 5% loss | 40 | -11.4 | 0.85 | 91.4 | 96.2 |
| 60 ± 20 ms | 20 | -5.2 | 5.31 | 68.4 | 85.8 |
| 60 ± 20 ms | 60 | -10.6 | 2.98 | 89.4 | 95.3 |

## Reference values for the acceptance scenarios

`gate_sim.py scen` runs the scenarios of `07-testing-and-validation.md` section 3 on seeds 0, 1
and 2. The table there quotes its output.

## What this says

1. **A plain threshold is enough when the worst-case separation is large.** From `sep_worst`
   9.7 dB upwards it let no bleed-only frame through and kept 99.9% of the user's speech energy.
   At 8.7 dB it leaked 1.7%, at 5.7 dB 2.4%, at -1.3 dB 11%. This is the `excellent` limit of
   10 dB.
2. **The partner-aware gate holds its leak near zero across the whole range.** What it gives up as
   coupling gets worse is the user's own speech during overlap.
3. **It is clean down to a typical separation of about 12 dB** (99.4% of own-speech energy, 98.6%
   during overlap) **and usable down to about 2 dB** (92.0% and 82.6%). Below that it falls off
   quickly: 81.6% and 62.9% at -0.9 dB. These are the `good` and `workable` limits.
4. **The coupling percentile matters most.** The median lets more than a third of bleed-only
   frames through. The 90th percentile and above are all tight. This is why calibration measures
   a distribution and not one number.
5. **Report loss does not matter; report lateness does.** 5% loss changed nothing. Reports that
   arrive later than the wait time let bleed through, and they also inflate the measured coupling
   during calibration, which then cuts own speech. The calibration therefore measures the lag and
   sets the wait time from it. On a very slow link (60 ± 20 ms) the longest wait time brings the
   user's speech back (85.8% to 95.3%), but about 3% of bleed-only frames still pass.
6. **A short hold while the partner talks is worth it.** See D10 in the decisions.
7. **The loud calibration step is what makes a plain threshold safe.** See the correction above.

## What it cannot say

- Real speech has different dynamics from the synthetic signal.
- Real rooms, microphone directivity and distance are replaced by one number and one decay time.
- How much louder a real person gets when excited. The model assumes 8 dB.
- RNNoise is not modelled. It lowers the noise floor and may change coupling slightly.
- Sound quality is not judged at all. Only levels and gate states are.
- Windows audio timing is not modelled. The output queue is tested separately.

## An idea that was tried and left out

With strong bleed, the partner's level reports also contain the user's own voice, picked up by
the partner's microphone. The gate then believes the partner is talking and uses the short hold
on the user's own speech. The idea: ignore a partner report when the user's own recent level
(within 30 ms) plus the coupling plus 3 dB explains it.

Mean of two seeds, defaults otherwise:

| coupl | Variant | leak%fr | solo% | allE% |
|---|---|---|---|---|
| -18 | as specified | 0.00 | 99.9 | 99.4 |
| -18 | with the idea | no change | no change | no change |
| -12 | as specified | 0.00 | 98.7 | 96.4 |
| -12 | with the idea | 0.00 | 99.4 | 96.4 |
| -8 | as specified | 0.00 | 94.2 | 92.0 |
| -8 | with the idea | 0.04 | 99.1 | 92.3 |
| -5 | as specified | 0.00 | 83.3 | 81.6 |
| -5 | with the idea | 0.37 | 97.1 | 84.3 |

More of the user's own speech frames pass when the bleed is very strong, but the passed energy
barely changes, and a little leak appears. (This was run before the correction above. The
partner-aware numbers it starts from did not change.) It adds a rule and a parameter for a case the advice
already handles by asking the user to move the microphone. It is listed under M11, not specified.
The script for this experiment was not kept in the repository.

## The gate test vector

`reference/gate_vector.json` holds 60 seconds of the -12 dB scene (seed 0): per frame the
microphone level and the partner envelope, both rounded to 0.01 dB, the parameters, and
the gate state the model produced with and without the partner's levels. Frames whose level lay
within 0.01 dB of a threshold were moved by 0.03 dB, so 32-bit and 64-bit arithmetic agree. The
gate opens 32 times in the partner-aware sequence and 25 times in the static one. Task M6-T1
makes the Rust gate reproduce both sequences. During planning an independent 32-bit
transcription of the pseudo-code reproduced them with no differing frame.

## Reproducing

Run from the repository root:

```bash
python3 docs/plan/reference/gate_sim.py base     # coupling sweep, -25 to -5 dB
python3 docs/plan/reference/gate_sim.py far      # -35 and -30 dB
python3 docs/plan/reference/gate_sim.py sweep    # parameter sweep at -18 and -12 dB
python3 docs/plan/reference/gate_sim.py net      # link delay, jitter and loss
python3 docs/plan/reference/gate_sim.py fine     # coupling in small steps, for the verdict limits
python3 docs/plan/reference/gate_sim.py scen     # the acceptance scenarios, seeds 0 to 2
python3 docs/plan/reference/gate_sim.py stats    # level spreads quoted in this appendix
python3 docs/plan/reference/gate_sim.py export > /tmp/gate_vector.json   # the test vector
```

Each takes a minute or two. Results are deterministic: every table above was produced on
2026-12-17 with the script as committed, and `export` reproduces the committed test vector byte
for byte. Needs Python 3 with numpy. Do not commit
the `__pycache__` folder it may create.

## Real versus simulated

To be filled in by task M5-T7 after H0b.

| Quantity | Simulated | Measured: AM8 ↔ A6V | Measured: AM8 ↔ headset |
|---|---|---|---|
| Coupling, median | | | |
| Coupling, 98th percentile minus median | about 5 dB | | |
| Loud voice minus normal voice (bleed `p95`, loud step minus normal step) | 8 dB by assumption | | |
| Typical separation minus worst-case separation | 13.4 dB | | |
| Own level, median minus hold-aware 10th percentile | about 3.5 dB (the plain 10th percentile is about 10 dB below the median) | | |
| Noise floor, detector | -68 dBFS (no RNNoise) | | |
| Lag | 10 ms | | |
