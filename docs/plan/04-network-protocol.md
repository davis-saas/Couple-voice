# 04. Network protocol

Everything here lives in `cv-net`, except the message types, which are in `cv-core` so that
`cv-sim` can use them without networking.

The pattern for QUIC with self-signed certificates on both sides was compiled and run; see
`appendix-a-verified-snippets.md`, program A2.

## 1. Overview

| Layer | Choice |
|---|---|
| Discovery | mDNS service discovery, plus manual IP entry |
| Transport | QUIC over UDP (`quinn`), TLS 1.3, IPv4 |
| Identity | One self-signed certificate per installation |
| Trust | Fingerprints pinned after a one-time 6-digit code comparison |
| Control messages | JSON, one message per line, on one bidirectional stream |
| Level reports | 18-byte QUIC datagrams, one every 10 ms in each direction |

What crosses the network: display names, microphone names, loudness numbers, calibration
statistics, and control messages. Never audio.

## 2. Identity

- Created on first run with `rcgen::generate_simple_self_signed(["couple-voice.local"])`.
- Stored in `identity.json` as the DER bytes of the certificate and of the PKCS#8 private key, each
  written as lower-case hexadecimal text. No extra encoding crate is needed.
- `fingerprint` = SHA-256 of the certificate DER, 32 bytes.
- `instance_id` = the first 16 hexadecimal characters of the fingerprint.

## 3. Discovery

| Item | Value |
|---|---|
| Service type | `_couplevoice._udp.local.` |
| Instance name | `<display name> <first 4 characters of instance_id>` |
| Host name | `cv-<instance_id>.local.` |
| Port | The QUIC port |
| TXT `v` | Protocol version, `1` |
| TXT `id` | `instance_id` |
| TXT `name` | Display name, at most 40 bytes of UTF-8 |

Each copy registers its own service with `enable_addr_auto()` and browses for the same type.
It ignores its own `id`. `ServiceResolved` produces `DiscoveryEvent::Found`; `ServiceRemoved`
produces `Lost`. Addresses are filtered to IPv4.

Manual connection takes `host:port` or just `host` (port 47800).

## 4. Transport

| Item | Value |
|---|---|
| Listen address | `0.0.0.0:47800`. If the port is taken, port 0 (any free port); discovery advertises the real one |
| ALPN | `cv/1` |
| Server name used when dialling | `couple-voice.local` |
| TLS | 1.3 only, `ring` provider |
| Keep-alive | 1 second |
| Idle timeout | 5 seconds |
| Datagram receive buffer | 64 kB |

One `quinn::Endpoint` per process both accepts and dials (`Endpoint::server` plus
`set_default_client_config`).

Both sides present their certificate. The certificate verifier on both sides accepts any
certificate but still verifies the handshake signature, so each side proves it holds the private
key for the certificate it shows. Whether the peer is trusted is decided after the handshake by
comparing its fingerprint with `peers.json`.

Who dials:

- **The user pressed Connect** on a discovered or typed address: that copy dials.
- **At start**: a copy that has trusted partners dials the most recently seen one, once, at its
  last known address. Its ID does not matter.
- **On discovery**: when discovery reports a trusted partner and no link is up, the copy dials the
  reported address. Its ID does not matter.
- **After a drop**: when a trusted link closes for any reason except `bye`, the copy with the
  smaller `instance_id` (string comparison) redials after 0.5, 1, 2, 5 seconds and then every
  5 seconds, at the last known address and any newer address from discovery. The other copy only
  accepts.
- If two connections to the same peer exist, keep the one dialled by the smaller `instance_id` and
  close the other with reason `duplicate`.

A copy always accepts a connection from a trusted partner while it has no link.

The address a copy stores for a partner is the address the last link came from or went to. One
socket both dials and accepts, so it is also the address to dial.

Stay disconnected: after the local user pressed Disconnect, the copy does not dial on its own
(not at discovery, not after a drop) until the user presses Connect, a trusted partner connects
to it, or the app restarts.

Windows shows a firewall prompt the first time the app listens. The user must allow private
networks. The README and the first-run screen say so.

## 5. Control stream

The dialling side opens one bidirectional stream immediately after the handshake. Each message is
one line of UTF-8 JSON ending in `\n`, at most 64 kB. Unknown fields are ignored. An unknown `t` is
ignored and logged. Every message has `t` (type).

### 5.1 Session messages

| `t` | Direction | Fields | Meaning |
|---|---|---|---|
| `hello` | Both, first message | `proto` (1), `app_version`, `instance_id`, `name`, `mic: {id_hash, name}` or null, `mode` (`off`, `monitor`, `process`), `trusted` (the sender has the receiver's fingerprint in its `peers.json`) | Introduces the sender |
| `device_changed` | Both | `mic: {id_hash, name}` or null | The sender picked another microphone |
| `mode_changed` | Both | `mode` | |
| `ping` | Both | `id`, `t_ms` | Sent every 2 seconds |
| `pong` | Both | `id`, `t_ms` (copied) | |
| `bye` | Both | `reason`: `quit`, `disconnect` or `forget` | Sender is closing on purpose. The receiver does not redial. It shows `NET_PARTNER_LEFT` and waits: the link comes back when the sender starts again or either user presses Connect |

If `proto` differs, both sides show "Your partner runs a different version" and close with reason
`version`.

A link is trusted when both `hello` messages say `trusted: true`. Until then, only `hello`, the
`pair_*` messages, `ping`, `pong` and `bye` are accepted, and level reports are ignored.

`bye` is sent when the app quits (`quit`), when the user presses Disconnect (`disconnect`) and
when the user removes the partner (`forget`).

### 5.2 Pairing messages

Run when a link is up and at least one `hello` said `trusted: false`. This covers the first
contact and the case where one user removed the other: the side that still has the old entry
treats the link as untrusted too, and replaces the entry when the pairing succeeds. `I` is the
side that dialled, `R` the other. `fpI` and `fpR` are the two certificate fingerprints as seen in the TLS
handshake. `||` joins bytes.

| Step | Message | Content |
|---|---|---|
| 1 | I → R `pair_commit` | `commit` = hex of `SHA-256("cv-pair-commit-v1" || nI || fpI || fpR)`, where `nI` is 32 random bytes |
| 2 | R → I `pair_nonce` | `nonce` = hex of `nR`, 32 random bytes |
| 3 | I → R `pair_reveal` | `nonce` = hex of `nI` |
| 4 | R checks | Recomputes the commit from `nI`. On mismatch, close with reason `pair_failed` |
| 5 | Both compute | `code = u32_be(SHA-256("cv-pair-sas-v1" || fpI || fpR || nI || nR)[0..4]) mod 1 000 000`, shown as six digits, `123 456` |
| 6 | Both users | Compare the codes by eye or aloud, press "They match" or "They differ" |
| 7 | Both → `pair_confirm` | `accept` true or false |
| 8 | Both | When both sent and received `accept: true`, store the peer in `peers.json` and send `pair_done` |

If either side sends `accept: false`, or 120 seconds pass at step 6, both close with reason
`pair_failed` and store nothing.

Why the commit: without it, a device in the middle could try nonces until both codes match. With
it, each side fixes its nonce before seeing the other's, so a device in the middle gets one blind
attempt with a one-in-a-million chance.

Test vector: `fpI` = bytes 0..31, `fpR` = bytes 32..63, `nI` = 32 × `0xAA`, `nR` = 32 × `0xBB`
gives commit `579ecde77a1014eafccdcae040625816d092e6bdee78833879105af3f853baee` and code `358186`.

### 5.3 Calibration messages

The host is the side whose user pressed Start. `session` is a random 8-character string.

| `t` | Direction | Fields | Meaning |
|---|---|---|---|
| `cal_start` | Host → guest | `session`, `steps: [{id, talker: "host"\|"guest"\|"none", duration_ms}]`, `countdown_ms`, `text_id` | Ask to begin. The guest's app shows the wizard |
| `cal_ready` | Guest → host | `session`, `ok`, `reason` if not ok | The guest's user accepted and the guest is ready (microphone chosen, stream running), or it refuses: `declined` (the user chose Not now), `busy` (another test is running), `no_mic` |
| `cal_step` | Host → guest | `session`, `id`, `starts_in_ms`, `duration_ms` | Both start the countdown now. Sent again for a repeated step |
| `cal_step_result` | Both | `session`, `id`, `ok`, `errors: [code]`, `warnings: [code]`, `summary` | Sent when a step's analysis is done. `summary` is the sender's statistics for the step, tagged by kind: `noise` (DSP spec 3.2), `own` (3.3) or `bleed` (3.4, with the step's lag); null when the step failed before any could be computed |
| `cal_abort` | Both | `session`, `reason`: `cancelled`, `timeout` or `mic_lost` | A user cancelled, a step timed out, or a microphone stream stopped. A dropped link aborts on both sides without a message (`link_lost`) |
| `cal_summary` | Both | `session`, `half` (this side's `me` block of the profile) | Sent after the last step passed on both sides |

Flow:

1. Host sends `cal_start`. Guest answers `cal_ready`.
2. For each step: host sends `cal_step`. Both count down `starts_in_ms`, record for
   `duration_ms`, analyse, and send `cal_step_result`.
3. If either result has `ok: false`, the host decides. Its interface offers Retry (sends the same
   `cal_step` again) or Cancel (`cal_abort`); `CAL_LISTENER_NOT_SILENT` also offers Continue (the
   host goes on to the next step). The guest's interface shows what failed and "Waiting for
   <host's name>". The guest can still cancel.
4. After the last step, both send `cal_summary`, build the full profile, and save it.

Before the first step, on `cal_ready` with `ok: true`, both sides set their `norm_offset_db` to 0
(DSP spec 2.4).

Timing: the countdown starts when the message arrives. The few milliseconds of network delay are
covered by the 300 ms that the analysis trims from each end of a step. If no `cal_step_result`
arrives within `duration_ms + 5 s`, the step fails with `CAL_TIMEOUT`.

`text_id` names the text the talker reads. Version 1 has one text set, so it is always 1
(`05-app-and-ui-spec.md` section 5, Calibrate). `steps`, `duration_ms` and `countdown_ms` come from
the host's `CalTiming`; the guest uses what the message says.

### 5.4 Call check messages

The call check (DSP spec 7) has two rounds. In each round one person talks and that person's PC
listens to its own Discord playback. `session` is a random 8-character string.

| `t` | Direction | Fields | Meaning |
|---|---|---|---|
| `check_start` | Host → guest | `session`, `talk_ms` (8000), `countdown_ms` (3000) | Ask to begin. The guest's app asks its user |
| `check_ready` | Guest → host | `session`, `ok`, `reason` if not ok | The guest's user accepted, or refused (`declined`, `busy`, `no_mic`) |
| `check_round` | Host → guest | `session`, `talker`: `host` or `guest`, `starts_in_ms`, `duration_ms` | Both start the countdown now |
| `check_result` | Talker → other | `session`, `talker`, `result`: `{ outcome: "pass" \| "fail" \| "no_speech", echo_level_db, echo_delay_ms }` | Sent by the round's talker when its analysis is done. The two numbers are null unless the outcome is `fail` |
| `check_abort` | Both | `session`, `reason` | Either user cancelled, or the link dropped |

Flow: `check_start`, `check_ready`; `check_round` with `talker: host`, then `check_result` from the
host; `check_round` with `talker: guest`, then `check_result` from the guest. Both PCs then show
both results. If no `check_result` arrives within `duration_ms + 5 s`, the check ends with
`CHECK_TIMEOUT`. A round that ended in `no_speech` can be repeated: the host sends its
`check_round` again when the host's user presses Try again. The guest's interface shows "Waiting
for <host's name>".

## 6. Level reports

One datagram per 10 ms frame in each direction while the sender's mode is `monitor` or `process`.
Format in `03-dsp-spec.md`, section 4.6.

- Sending: the capture thread pushes the report into a ring and unparks the sender thread, which
  calls `Connection::send_datagram`. If that returns an error because the link is closing, the
  report is dropped.
- Receiving: a task loops on `read_datagram`, stamps each report with the monotonic clock at the
  moment it is read, and pushes `(arrival, report)` into the ring the capture thread drains.
- Loss and reordering are tolerated by design (DSP spec 4.1). There is no retransmission.

`LinkStats` exposes `rtt` (from `quinn`), `reports_sent`, `reports_received`, `reports_dropped_local`.

## 7. Failure behaviour

| Event | Engine | Interface (`link` in `AppState`) |
|---|---|---|
| No report for 100 ms | Gate uses the static threshold | After 1 s: `connected` with `reports_ok` false, shown as "Connected, updates delayed" |
| Connection idle timeout (5 s) | Stays on the static threshold | `reconnecting`, shown as "Reconnecting…" |
| Partner sent `bye` | Stays on the static threshold | `idle`, with the notice `NET_PARTNER_LEFT` |
| Reconnected | Partner-aware again from the first report | `connected` |
| Partner changed microphone | Loads the matching profile, or static threshold with a banner | "New microphone on partner's PC. Calibrate to use the smart gate." |

## 8. Security notes

- The private key is stored unencrypted in the user's profile folder. Anyone who can read that
  folder can impersonate this copy to the partner. This is stated in `SECURITY.md`.
- A trusted peer can send level reports, calibration requests and call check requests. It cannot
  change settings on this PC, start or stop streams, or read anything else. A calibration and a
  call check always need the local user to accept first.
- The listener is bound to all interfaces. Untrusted connections can only complete the handshake
  and attempt pairing, which needs the local user's confirmation. After 3 failed pairings from the
  same address within a minute, further attempts from it are refused for 5 minutes.
- No message carries a file path, a command, or anything that is executed.
