# 08. Release and licensing

## 1. Project licence

MIT. `LICENSE` in the repository root, copyright "Couple Voice contributors".

## 2. Dependency licences

Allowed: MIT, Apache-2.0, BSD-1-Clause, BSD-2-Clause, BSD-3-Clause, ISC, Zlib, Unicode-3.0,
MPL-2.0, CC0-1.0, OpenSSL. `cargo deny check licenses` enforces this in `check.sh` and CI.
BSD-1-Clause is there for `assert_no_alloc`, which is used in tests only and is not shipped.

Not allowed: GPL, LGPL, AGPL, any "non-commercial" or "research only" licence, and anything with
no licence.

Notable dependencies:

| Dependency | Licence | Note |
|---|---|---|
| `nnnoiseless` | BSD-3-Clause | Includes the RNNoise model weights, same licence |
| `cpal` | Apache-2.0 | |
| `quinn`, `rustls`, `rcgen`, `tokio` | MIT or Apache-2.0 (rustls also ISC) | |
| `ring` | Apache-2.0 and ISC | Check what `cargo deny` reports and add to the allow list only what it names |
| `mdns-sd` | Apache-2.0 or MIT | |
| `rubato`, `rtrb`, `hound` | MIT or Apache-2.0 | |
| Tauri and plugins | MIT or Apache-2.0 | |
| WebView2 runtime | Microsoft | Already part of Windows 11. Not shipped by us |
| VB-CABLE | Donationware, VB-Audio | Not shipped by us. See section 4 |

## 3. Third-party notices

`THIRD_PARTY_NOTICES.md` is generated, never hand-written:

- Rust: `cargo about generate about.hbs` with `about.toml` listing the accepted licences.
- JavaScript: `pnpm licenses list --prod --json`, turned into the same format by
  `scripts/notices.sh`.

The installer includes the file. The Settings screen links to it.

## 4. Code from other projects

The research in `PLAN.md` reviewed several projects. Rules for using them:

| Project | Licence | May copy code? |
|---|---|---|
| Vox | MIT | Yes, with the copyright line in the notices file |
| sonero | MIT | Yes, same. It is C++, so in practice ideas only |
| AudioManager | Apache-2.0 | Yes, keeping its NOTICE text. Its name and logo are excluded |
| noisegate | Check its `LICENSE` on the day | Only if MIT, Apache or BSD |
| DeepFilterNet | MIT or Apache-2.0, code and weights | Yes (M11 only) |
| magic-mic | None | No |
| werman/noise-suppression-for-voice, Equalizer APO | GPL | No. Do not read their code while writing ours |

Prefer writing from the specification in this folder. Copy only when it clearly saves work, mark
the copied part with a comment naming the source and licence, and add it to the notices.

VB-CABLE: the app detects it and links to `https://vb-audio.com/Cable/`. The README says that
VB-CABLE is a separate product by VB-Audio, free to use and funded by donations. The installer
never contains or downloads it.

## 5. Documents for users

### README.md outline

1. What it does, in three sentences, with one screenshot.
2. What you need: two Windows 11 PCs on the same network, headphones, VB-CABLE for the mic chain.
3. Install: download from Releases; the SmartScreen step if unsigned; the firewall prompt.
4. First use: name, microphone, pair, microphone test.
5. Mic chain: install VB-CABLE, switch on, the five Discord settings.
6. What the verdicts mean and what to do about each.
7. Privacy: section below, in full.
8. Troubleshooting table.
9. How it works: one diagram and a link to `PLAN.md`.
10. Building from source. Licence. Credits.

### Privacy statement (use this text)

> Couple Voice does not send audio anywhere. Your microphone signal is processed on your PC and
> handed to the virtual cable on the same PC. The only thing sent to your partner's PC is a
> loudness number a hundred times a second, the names of your PC and microphone, and the results
> of the microphone test. This travels encrypted over your home network. Nothing is sent to the
> internet. There is no account and no usage tracking. Diagnostics files are created only when you
> ask and stay on your PC unless you share them.

### SECURITY.md outline

- Supported version: latest release.
- How to report: GitHub private vulnerability reporting.
- What is in scope: the pairing protocol, the link, files in the data folder.
- Known limits: the private key is stored unencrypted in the user profile; other devices on the
  network can see the mDNS announcement with the display name; pairing protects against a device
  in the middle only if the users actually compare the six digits.

## 6. Code signing (gate G3)

Unsigned installers work but show a SmartScreen warning. Facts about signing services change, so
check each on the day before presenting the choice.

| Option | Cost | Notes as known in December 2026 |
|---|---|---|
| Unsigned, with instructions | Free | Fine for personal use and early releases |
| SignPath Foundation | Free for open-source projects, by application | Needs a public repository with an OSI licence and builds from CI. Certificate is in their name |
| Microsoft's cloud signing service | Monthly fee | Eligibility for individuals is limited by country. Check current rules |
| Own OV or EV certificate | Yearly fee | Needs identity validation and a hardware token or cloud HSM |

Recommendation: release 0.1.0 unsigned, apply to SignPath Foundation after publishing.

## 7. Versions and releases

- Semantic versioning. The version lives in `[workspace.package]` and `tauri.conf.json`; a test
  checks they match.
- `CHANGELOG.md` in "Keep a Changelog" form, updated in the same commit as the change.
- Tag `vX.Y.Z` triggers `release.yml`, which builds on Windows and creates a draft release with
  the installer, `cv-probe.exe` and `SHA256SUMS.txt`. A person publishes the draft.
- The protocol version (`proto` in `hello`) increases only when two copies could no longer talk.

## 8. Release checklist

1. `STATUS.md` shows every task of M0 to M10 done and every H check passed on the release
   candidate.
2. `./scripts/check.sh` passes on the tagged commit; CI green.
3. Notices regenerated; licence check clean.
4. README followed from scratch by the user on one PC.
5. Version numbers and changelog updated.
6. Tag, wait for the draft release, download the installer from the draft, install it, run H2
   steps 1 to 4 once more, publish.
