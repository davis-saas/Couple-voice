# Appendix B: the design simulation

Before the specifications were written, the gate design was tried in a numeric model. The model is
`reference/gate_sim.py` (Python 3 with numpy). It was run on 2026-12-10. This appendix records what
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
- **Calibration** as specified: silence, own speech, partner normal, partner loud. Thresholds and
  the coupling percentile come from it.
- **The gate** exactly as in the DSP specification section 4.2.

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
| -35 | -36.7 | -33.9 | 23.6 | 28.7 | static | 2.85 | -6.4 | 99.5 | 99.9 | 100.0 | 100.0 |
| -35 | | | | | partner-aware | 0.05 | -11.6 | 100.0 | 99.9 | 100.0 | 100.0 |
| -30 | -32.8 | -29.3 | 18.7 | 24.0 | static | 4.03 | -4.1 | 99.1 | 99.8 | 100.0 | 100.0 |
| -30 | | | | | partner-aware | 0.03 | -12.0 | 100.0 | 99.3 | 100.0 | 100.0 |
| -25 | -28.7 | -24.5 | 13.7 | 19.0 | static | 6.15 | -3.0 | 98.6 | 98.7 | 100.0 | 100.0 |
| -25 | | | | | partner-aware | 0.00 | -12.3 | 100.0 | 97.5 | 99.8 | 99.9 |
| -18 | -22.7 | -17.6 | 6.7 | 12.1 | static | 11.81 | -2.1 | 96.3 | 98.1 | 99.9 | 99.9 |
| -18 | | | | | partner-aware | 0.00 | -13.6 | 99.9 | 91.6 | 98.6 | 99.4 |
| -12 | -17.0 | -11.6 | 0.7 | 6.1 | static | 43.30 | -0.6 | 95.8 | 98.6 | 100.0 | 99.9 |
| -12 | | | | | partner-aware | 0.00 | -16.6 | 98.7 | 73.8 | 91.7 | 96.4 |
| -8 | -13.3 | -7.6 | -3.3 | 2.1 | static | 77.83 | -0.1 | 95.8 | 98.8 | 100.0 | 99.9 |
| -8 | | | | | partner-aware | 0.00 | -20.3 | 94.2 | 58.0 | 82.6 | 92.0 |
| -5 | -10.4 | -4.7 | -6.3 | -0.9 | static | 88.58 | -0.0 | 95.7 | 99.3 | 100.0 | 99.9 |
| -5 | | | | | partner-aware | 0.00 | -24.7 | 83.3 | 39.4 | 62.9 | 81.6 |

## Results: parameter sweep at -12 dB coupling

Partner-aware gate. Only the named value differs from the defaults.

| Variant | leak%fr | bleed_dB | solo% | dt% | dtE% | allE% |
|---|---|---|---|---|---|---|
| Defaults (98th percentile, margins 4 and 2) | 0.00 | -16.6 | 98.7 | 73.8 | 91.7 | 96.4 |
| Margins 2 and 0 | 0.00 | -14.1 | 99.5 | 83.7 | 95.9 | 98.2 |
| Margins 6 and 3 | 0.00 | -17.3 | 98.0 | 66.1 | 87.8 | 94.7 |
| 95th percentile | 0.00 | -15.6 | 98.9 | 76.2 | 92.6 | 96.8 |
| 90th percentile | 0.00 | -15.0 | 99.1 | 81.1 | 94.3 | 97.5 |
| 90th percentile, margins 2 and 0 (Relaxed) | 0.66 | -11.1 | 99.7 | 89.5 | 97.7 | 99.0 |
| 50th percentile | 35.53 | -2.1 | 99.8 | 95.4 | 99.2 | 99.6 |
| Partner hold 0 ms | 0.00 | -150.0 | 97.1 | 64.5 | 89.0 | 95.2 |
| Partner hold 80 ms | 0.00 | -12.1 | 99.4 | 78.8 | 92.6 | 96.8 |
| Partner hold 200 ms | 0.00 | -9.5 | 99.6 | 90.4 | 95.6 | 98.1 |
| Envelope window 80 ms | 0.00 | -16.3 | 99.7 | 79.7 | 94.5 | 97.6 |
| Envelope window 250 ms | 0.00 | -16.5 | 97.5 | 69.4 | 89.4 | 95.2 |

## Results: the link, at -12 dB coupling

| Link (delay ± jitter, loss) | `w_ms` | C_hi | leak%fr | dtE% | allE% |
|---|---|---|---|---|---|
| 2 ± 1 ms | 10 | -11.6 | 0.00 | 91.7 | 96.4 |
| 8 ± 3 ms | 20 | -11.6 | 0.00 | 91.7 | 96.4 |
| 8 ± 3 ms, 5% loss | 20 | -11.6 | 0.00 | 91.8 | 96.4 |
| 15 ± 10 ms, 2% loss | 20 | -11.3 | 0.89 | 91.2 | 96.1 |
| 15 ± 10 ms, 2% loss | 30 | -11.5 | 0.32 | 91.6 | 96.3 |
| 30 ± 15 ms, 5% loss | 20 | -9.5 | 3.43 | 86.1 | 93.8 |
| 30 ± 15 ms, 5% loss | 40 | -11.3 | 0.85 | 91.4 | 96.2 |
| 60 ± 20 ms | 20 | -4.5 | 4.96 | 64.7 | 84.1 |

## What this says

1. **A fixed threshold is not enough in this model, even with good separation.** Short loud
   moments open it, and the 200 ms hold keeps it open. At 13.7 dB separation it passed 6% of
   bleed-only frames; the partner-aware gate passed none.
2. **The partner-aware gate holds its leak near zero across the whole range.** What it gives up as
   coupling gets worse is the user's own speech during overlap.
3. **It stays usable down to about -3 dB separation** (92% of own-speech energy overall), and
   degrades below that. This is where the `poor` band starts.
4. **The coupling percentile matters most.** The median lets a third of bleed through. The 90th
   percentile and above are all tight. This is why calibration measures a distribution and not
   one number.
5. **Report loss does not matter; report lateness does.** 5% loss changed nothing. Reports that
   arrive later than the wait time let bleed through, and they also inflate the measured coupling
   during calibration, which then cuts own speech. The calibration therefore measures the lag and
   sets the wait time from it.
6. **A short hold while the partner talks is worth it.** See D10 in the decisions.

## What it cannot say

- Real speech has different dynamics from the synthetic signal.
- Real rooms, microphone directivity and distance are replaced by one number and one decay time.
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
barely changes, and a little leak appears. It adds a rule and a parameter for a case the advice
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
python3 docs/plan/reference/gate_sim.py stats    # level spreads quoted in this appendix
python3 docs/plan/reference/gate_sim.py export > /tmp/gate_vector.json   # the test vector
```

Each takes under a minute. Results are deterministic: the four tables above were reproduced
exactly on 2026-12-10 after the last change to the script. Needs Python 3 with numpy. Do not commit
the `__pycache__` folder it may create.

## Real versus simulated

To be filled in by task M5-T7 after H0b.

| Quantity | Simulated | Measured: AM8 ↔ A6V | Measured: AM8 ↔ headset |
|---|---|---|---|
| Coupling, median | | | |
| Coupling, 98th percentile minus median | about 5 dB | | |
| Own level, median minus hold-aware 10th percentile | about 3.5 dB (the plain 10th percentile is about 10 dB below the median) | | |
| Noise floor, detector | -68 dBFS (no RNNoise) | | |
| Lag | 10 ms | | |
