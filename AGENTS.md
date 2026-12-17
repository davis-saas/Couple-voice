# Instructions for coding agents

Couple Voice is a small Windows app that stops two people in one room from being picked up by
each other's microphones during voice chat. The plan is in `docs/plan/`. Follow it.

## At the start of every session

1. Read this file.
2. Read `docs/plan/STATUS.md`. It names the next task and anything waiting for the user.
3. Read that task in `docs/plan/06-milestones.md` and every document its **Spec** line names.
4. Do that one task. Do not start a second task in the same session unless the first is fully
   done and pushed.

If the user asks for something else, do what the user asks. The user's instructions and your
session's own rules (branch, pull requests, permissions) come before this file.

## Commands

| Purpose | Command |
|---|---|
| Everything that can be verified on Linux | `./scripts/check.sh` |
| Type-check the Windows audio code | `./scripts/check-windows.sh` |
| One crate's tests | `cargo test -p cv-core` |
| Two virtual PCs end to end (from M5-T4) | `cargo test -p cv-rig` |
| Simulation acceptance | `cargo test -p cv-sim --release` |
| Interface in a browser with fake data | `cd app && pnpm dev`, then open `/?fixture=<name>` |
| Interface tests and screenshots | `cd app && pnpm test && pnpm test:e2e` |
| CI result for the current branch | See `docs/plan/02-architecture.md` section 11 |

The Tauri crate (`app/src-tauri`) and anything that needs Windows are built only by the CI
`windows` job. Push, then read the job result.

## Rules

1. **The specifications decide.** Formulas, constants, message formats, texts and interfaces are
   in `docs/plan/`. If a specification is wrong, unclear or cannot be built, fix the
   specification and add an entry to `docs/plan/09-decisions.md` in the same commit as the code.
   Never let code and specification drift apart silently.
2. **Thresholds are findings.** If a test with a numeric threshold from the plan fails, look for
   the bug first. If the code is right and the threshold is not reachable, stop, write down the
   measured numbers, and ask the user. Do not lower a threshold, widen a tolerance, skip or
   delete a test to get a green run.
3. **Real-time code does not allocate, lock, log or block.** This applies to everything called
   from `CaptureSink::on_frame` and `RenderSource::fill`. See `docs/plan/02-architecture.md`
   section 7. Every such function has a no-allocation test.
4. **No audio leaves the PC and no audio is stored.** Level numbers only. The single exception is
   `cv-probe record`, which writes a local file when the user runs it. Do not add logging, traces,
   tests or diagnostics that contain samples.
5. **No network traffic except to the paired partner on the local network.** No telemetry, no
   update checks, and nothing fetched at run time or by build scripts. Builds download only the
   packages named in the lock files.
6. **Dependencies come from the list** in `docs/plan/02-architecture.md` section 4. A new one
   needs a decisions entry and must pass `cargo deny`. Nothing under GPL or LGPL.
7. **Do not write library calls from memory.** `cpal`, `rubato`, `nnnoiseless`, `quinn`, `rustls`,
   `rcgen`, `mdns-sd`, `rand`, `ts-rs` and Tauri have all changed their APIs recently. Start from
   `docs/plan/appendix-a-verified-snippets.md` and read the crate source under
   `~/.cargo/registry/src/` when in doubt.
8. **`unsafe` only in `crates/cv-audio/src/windows/`**, each block with a one-line safety comment.
9. **No `unwrap`, `expect` or `panic!` outside tests.**
10. **The app changes Windows settings only on an explicit click**, and never installs drivers or
    other software. VB-CABLE is never bundled or downloaded.
11. **Plain words in everything the user reads**: interface text, `cv-probe` output, README. Short
    sentences, numbers with units, no audio-engineering jargon.
12. **Stay inside the task.** If you find a problem elsewhere, add a line under "Follow-ups" in
    `STATUS.md` instead of fixing it on the side.
13. **Do not copy code from GPL projects** and do not read them while writing this code. See
    `docs/plan/08-release-and-licensing.md` section 4.

## What you cannot verify

You have no microphone, no Windows and no Discord. Code that needs them is "built, not validated"
until the user runs the matching hardware check (H0a to H3 in
`docs/plan/07-testing-and-validation.md`). Say so in `STATUS.md` and in your summary. Never write
"works" or "verified" about something only the user's PCs can show.

When a task is marked **STOP**, give the user the steps from the validation document, word for
word where possible, with the link to the CI run that holds the files. Then continue only with the
tasks that task lists under "Meanwhile".

Interface tasks: tests passing is not enough. Open the screenshots and look at them.

## Definition of done for a task

- Every line under the task's **Done when** is true.
- `./scripts/check.sh` exits 0.
- The CI run for your last commit is green on both jobs (from task M0-T4 on; before it there is
  no CI).
- `docs/plan/STATUS.md` is updated: task status, the "Now" block, one line in the log.
- Specifications and `09-decisions.md` are updated if anything changed.
- Commits are pushed.

## Commits

- Message: `M3-T2: listener statistics for calibration`, then a short body saying what was verified
  and how.
- Small commits are fine. Do not mix two tasks in one commit.
- Follow your session's branch rules. Do not open a pull request unless the user asks.
- Never commit: files from the data folder, WAV files with real voices, anything under
  `app/node_modules`, `app/dist`, `target`. The one exception: the text reports and `.cvtrace`
  files the user sends back from a hardware check go into `docs/validation/` and
  `testdata/traces/`. They hold numbers and device names, no audio.

## At the end of every session

Tell the user, in a few sentences: what was done, what was checked and how, what is not validated
yet, and what the next task is.
