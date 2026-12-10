# Appendix A: verified code snippets

Several libraries in this project changed their APIs in recent releases. Code written from memory of
older versions will not compile. The three programs below were compiled on 2026-12-10 against the
exact versions the plan names, and they are the reference for how to call those libraries.

| Program | What it proves | How it was checked |
|---|---|---|
| A1 DSP probe | `nnnoiseless` 0.5.2 scaling, delay and cost; `rubato` 5.1.0 fixed-ratio resampling; `rtrb` 0.4.1 | Built and run on Linux |
| A2 network probe | `quinn` 0.11.12 with `rustls` 0.23.48 and `rcgen` 0.14.12: both sides show a self-signed certificate, fingerprints are read after the handshake, a stream and datagrams work; `mdns-sd` 0.22.1 register and browse | Built and run on Linux |
| A3 Windows audio probe | `cpal` 0.18.2 capture, render and loopback calls; Windows endpoint volume through the `windows` crate 0.62 | Type-checked only, with `cargo check --target x86_64-pc-windows-msvc` and `--target x86_64-pc-windows-gnu`. It has never run on Windows. |

Use them as a starting point, not as finished modules: they have no error recovery and A3 does
nothing useful with the audio.

## Measured results

From A1 (one run, 4-core cloud machine):

- RNNoise output lags its input by exactly 480 samples (10 ms).
- Input must be scaled by 32768 before `process_frame` and the output divided by 32768.
- Silence in gives exact zeros out.
- White noise at -35.2 dBFS came out at -53.6 dBFS (about 18 dB lower).
- A synthetic voiced signal at -20.5 dBFS came out at -20.5 dBFS with a mean voice probability of 0.69, so synthetic speech can be used in tests that include RNNoise.
- One 10 ms frame costs about 45 microseconds (0.45% of one core).
- `Fft::<f32>::new(44100, 48000, 441, 1, FixedSync::Input)` takes 441 frames in and gives 480 out per call, with an output delay of 240 frames. A 1 kHz sine kept its level to within 0.01 dB.

From A2 (loopback interface):

- Datagram round trip: mean 0.12 ms, worst 0.25 ms.
- Largest datagram: 1162 bytes.
- `rustls::crypto::ring::default_provider` is marked deprecated in rustls 0.23.48 (it has no post-quantum key exchange). It still works. The project builds with warnings as errors, so the call needs `#[allow(deprecated)]` with a comment.
- mDNS registered and resolved its own service inside a container.

From A3:

- `cargo check` for a Windows target works from Linux for crates that have no C code. It fails for anything that depends on `ring` (the build script needs `lib.exe`). This is why `cv-audio` must not depend on `cv-net`.

## API differences to watch for

- `cpal` 0.18: `build_input_stream` takes `StreamConfig` by value and a fourth `timeout` argument. `SampleRate` is a plain `u32`. There is one `cpal::Error` type. `DeviceTrait::id()` returns a `DeviceId` that prints to and parses from a string. `description()?.name()` replaces the old `name()`. Output streams convert format automatically on Windows; capture streams do not, so capture must use `default_input_config()`.
- `rubato` 5: the types are `Fft`, `Async` and `Slip`. Buffers go through `audioadapter` wrappers. The old `FftFixedIn` and `SincFixedIn` names no longer exist.
- `nnnoiseless`: set `default-features = false`, otherwise it pulls in `clap`, `hound` and `dasp` for its command-line tool.
- `rcgen` 0.14: `generate_simple_self_signed` returns `CertifiedKey { cert, signing_key }`.
- `quinn` 0.11: build the TLS configs with rustls, then wrap them in `QuicClientConfig` and `QuicServerConfig`. Set the ALPN protocol on both. `peer_identity()` downcasts to `Vec<CertificateDer<'static>>`.

## A1: DSP probe

`Cargo.toml`:

```toml
[dependencies]
nnnoiseless = { version = "0.5.2", default-features = false }
rubato = "5.1.0"
rtrb = "0.4.1"
```

`src/main.rs`:

```rust
use nnnoiseless::DenoiseState;
use rubato::audioadapter_buffers::direct::InterleavedSlice;
use rubato::{Fft, FixedSync, Indexing, Resampler};
use std::time::Instant;

const N: usize = 480;

struct Lcg(u64);
impl Lcg {
    fn next(&mut self) -> f32 {
        self.0 = self.0.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((self.0 >> 40) as f32 / (1u64 << 24) as f32) * 2.0 - 1.0
    }
}

fn rms_db(x: &[f32]) -> f32 {
    let p: f32 = x.iter().map(|v| v * v).sum::<f32>() / x.len() as f32;
    10.0 * (p + 1e-12).log10()
}

/// speech-like: harmonics of a wandering pitch, formant-ish weights, 4 Hz syllable modulation
fn voiced(len: usize, seed: u64) -> Vec<f32> {
    let mut r = Lcg(seed);
    let mut out = vec![0.0f32; len];
    let mut phase = 0.0f64;
    for (i, o) in out.iter_mut().enumerate() {
        let t = i as f64 / 48000.0;
        let f0 = 120.0 + 15.0 * (2.0 * std::f64::consts::PI * 0.7 * t).sin();
        phase += 2.0 * std::f64::consts::PI * f0 / 48000.0;
        let mut s = 0.0f64;
        for h in 1..=30 {
            let f = f0 * h as f64;
            let w = 1.0 / (1.0 + ((f - 600.0) / 400.0).powi(2)) + 0.5 / (1.0 + ((f - 1700.0) / 500.0).powi(2));
            s += w * (phase * h as f64).sin();
        }
        let syl = (0.5 - 0.5 * (2.0 * std::f64::consts::PI * 4.0 * t).cos()).powf(1.5);
        *o = (0.08 * s * syl) as f32 + 0.002 * r.next();
    }
    out
}

fn denoise(input: &[f32]) -> (Vec<f32>, Vec<f32>) {
    let mut st = DenoiseState::new();
    let mut out = vec![0.0f32; input.len()];
    let mut vads = vec![];
    let mut ibuf = [0.0f32; N];
    let mut obuf = [0.0f32; N];
    for (ci, co) in input.chunks_exact(N).zip(out.chunks_exact_mut(N)) {
        for (a, b) in ibuf.iter_mut().zip(ci) { *a = b * 32768.0; }
        let vad = st.process_frame(&mut obuf, &ibuf);
        for (a, b) in co.iter_mut().zip(obuf.iter()) { *a = b / 32768.0; }
        vads.push(vad);
    }
    (out, vads)
}

fn best_lag(x: &[f32], y: &[f32], max_lag: i32) -> (i32, f64) {
    let mut best = (0, f64::MIN);
    let n = x.len() as i32;
    for lag in -max_lag..=max_lag {
        let mut acc = 0.0f64;
        for i in max_lag..(n - max_lag) {
            acc += x[i as usize] as f64 * y[(i + lag) as usize] as f64;
        }
        if acc > best.1 { best = (lag, acc); }
    }
    best
}

fn main() {
    // 1. delay + level through RNNoise on a speech-like signal
    let sp = voiced(48000 * 4, 1);
    let (out, vads) = denoise(&sp);
    let (lag, _) = best_lag(&sp[48000..96000], &out[48000..96000], 1500);
    println!("speechlike: in {:.1} dBFS  out {:.1} dBFS  lag(out vs in) = {} samples  mean vad {:.2}",
        rms_db(&sp[48000..]), rms_db(&out[48000..]), lag, vads.iter().sum::<f32>() / vads.len() as f32);
    // 2. white noise attenuation
    let mut r = Lcg(7);
    let wn: Vec<f32> = (0..48000 * 4).map(|_| 0.03 * r.next()).collect();
    let (wo, wv) = denoise(&wn);
    println!("white noise: in {:.1} dBFS  out {:.1} dBFS (last 2 s)  mean vad {:.2}",
        rms_db(&wn[96000..]), rms_db(&wo[96000..]), wv.iter().sum::<f32>() / wv.len() as f32);
    // 3. speech-like + noise
    let mix: Vec<f32> = sp.iter().zip(&wn).map(|(a, b)| a + b).collect();
    let (mo, _) = denoise(&mix);
    println!("mix: in {:.1} dBFS out {:.1} dBFS", rms_db(&mix[96000..]), rms_db(&mo[96000..]));
    // 4. silence in -> exact zeros out?
    let z = vec![0.0f32; 48000];
    let (zo, _) = denoise(&z);
    println!("silence: out max abs = {:e}", zo.iter().fold(0.0f32, |m, v| m.max(v.abs())));
    // 5. cost per frame
    let mut st = DenoiseState::new();
    let mut ibuf = [0.0f32; N];
    let mut obuf = [0.0f32; N];
    let t0 = Instant::now();
    let frames = 3000;
    for k in 0..frames {
        for (i, a) in ibuf.iter_mut().enumerate() { *a = mix[(k * N + i) % mix.len()] * 32768.0; }
        st.process_frame(&mut obuf, &ibuf);
    }
    let per = t0.elapsed().as_secs_f64() / frames as f64;
    println!("rnnoise cost: {:.1} us per 10 ms frame ({:.2}% of real time)", per * 1e6, per / 0.010 * 100.0);

    // 6. rubato 5 fixed-ratio mono 44.1k -> 48k
    let mut rs = Fft::<f32>::new(44100, 48000, 441, 1, FixedSync::Input).unwrap();
    let secs = 2usize;
    let inp: Vec<f32> = (0..44100 * secs).map(|i| (2.0 * std::f32::consts::PI * 1000.0 * i as f32 / 44100.0).sin() * 0.5).collect();
    let mut outp = vec![0.0f32; 48000 * secs + 4096];
    let in_ad = InterleavedSlice::new(&inp, 1, inp.len()).unwrap();
    let cap = outp.len();
    let mut out_ad = InterleavedSlice::new_mut(&mut outp, 1, cap).unwrap();
    let mut idx = Indexing { input_offset: 0, output_offset: 0, active_channels_mask: None, partial_len: None };
    let mut left = inp.len();
    let (mut tot_in, mut tot_out) = (0usize, 0usize);
    let mut next = rs.input_frames_next();
    while left >= next {
        let (ni, no) = rs.process_into_buffer(&in_ad, &mut out_ad, Some(&idx)).unwrap();
        idx.input_offset += ni; idx.output_offset += no; left -= ni; tot_in += ni; tot_out += no;
        next = rs.input_frames_next();
    }
    println!("rubato Fft 44.1k->48k: in {} out {} ratio {:.5} delay {} frames, in_next {} out_max {}",
        tot_in, tot_out, tot_out as f64 / tot_in as f64, rs.output_delay(), rs.input_frames_next(), rs.output_frames_max());
    println!("resampled 1 kHz level: {:.2} dBFS (expect -9.03)", rms_db(&outp[24000..72000]));

    // 7. rtrb basic
    let (mut tx, mut rx) = rtrb::RingBuffer::<f32>::new(1024);
    tx.push(1.0).unwrap();
    println!("rtrb ok: {:?} slots {}", rx.pop().ok(), tx.slots());
}
```

## A2: network probe

`Cargo.toml`:

```toml
[dependencies]
quinn = { version = "0.11.12", default-features = false, features = ["runtime-tokio", "rustls-ring"] }
rustls = { version = "0.23.48", default-features = false, features = ["ring", "std"] }
rcgen = { version = "0.14.12", default-features = false, features = ["ring", "pem"] }
tokio = { version = "1.54", features = ["rt-multi-thread", "macros", "time", "sync", "net", "io-util"] }
mdns-sd = "0.22.1"
sha2 = "0.10"
bytes = "1"
anyhow = "1"
```

`src/main.rs`:

```rust
use std::any::Any;
use std::net::SocketAddr;
use std::sync::Arc;
use std::time::{Duration, Instant};

use anyhow::{Context, Result};
use bytes::Bytes;
use rustls::client::danger::{HandshakeSignatureValid, ServerCertVerified, ServerCertVerifier};
use rustls::crypto::{CryptoProvider, verify_tls12_signature, verify_tls13_signature};
use rustls::pki_types::{CertificateDer, PrivateKeyDer, PrivatePkcs8KeyDer, ServerName, UnixTime};
use rustls::server::danger::{ClientCertVerified, ClientCertVerifier};
use rustls::{DigitallySignedStruct, DistinguishedName, SignatureScheme};
use sha2::{Digest, Sha256};

/// Accepts any certificate but still checks the handshake signature, so the peer must hold the
/// private key of the certificate it shows. Trust is decided afterwards by fingerprint pinning.
#[derive(Debug)]
struct AnyCertButProvePossession(Arc<CryptoProvider>);

impl ServerCertVerifier for AnyCertButProvePossession {
    fn verify_server_cert(&self, _e: &CertificateDer<'_>, _i: &[CertificateDer<'_>], _n: &ServerName<'_>, _o: &[u8], _t: UnixTime) -> Result<ServerCertVerified, rustls::Error> {
        Ok(ServerCertVerified::assertion())
    }
    fn verify_tls12_signature(&self, m: &[u8], c: &CertificateDer<'_>, d: &DigitallySignedStruct) -> Result<HandshakeSignatureValid, rustls::Error> {
        verify_tls12_signature(m, c, d, &self.0.signature_verification_algorithms)
    }
    fn verify_tls13_signature(&self, m: &[u8], c: &CertificateDer<'_>, d: &DigitallySignedStruct) -> Result<HandshakeSignatureValid, rustls::Error> {
        verify_tls13_signature(m, c, d, &self.0.signature_verification_algorithms)
    }
    fn supported_verify_schemes(&self) -> Vec<SignatureScheme> {
        self.0.signature_verification_algorithms.supported_schemes()
    }
}
impl ClientCertVerifier for AnyCertButProvePossession {
    fn root_hint_subjects(&self) -> &[DistinguishedName] { &[] }
    fn verify_client_cert(&self, _e: &CertificateDer<'_>, _i: &[CertificateDer<'_>], _t: UnixTime) -> Result<ClientCertVerified, rustls::Error> {
        Ok(ClientCertVerified::assertion())
    }
    fn verify_tls12_signature(&self, m: &[u8], c: &CertificateDer<'_>, d: &DigitallySignedStruct) -> Result<HandshakeSignatureValid, rustls::Error> {
        verify_tls12_signature(m, c, d, &self.0.signature_verification_algorithms)
    }
    fn verify_tls13_signature(&self, m: &[u8], c: &CertificateDer<'_>, d: &DigitallySignedStruct) -> Result<HandshakeSignatureValid, rustls::Error> {
        verify_tls13_signature(m, c, d, &self.0.signature_verification_algorithms)
    }
    fn supported_verify_schemes(&self) -> Vec<SignatureScheme> {
        self.0.signature_verification_algorithms.supported_schemes()
    }
}

struct Identity { cert: CertificateDer<'static>, key: PrivateKeyDer<'static>, fp: [u8; 32] }

fn new_identity() -> Result<Identity> {
    let ck = rcgen::generate_simple_self_signed(vec!["couple-voice.local".to_string()])?;
    let cert: CertificateDer<'static> = ck.cert.der().clone();
    let key = PrivateKeyDer::Pkcs8(PrivatePkcs8KeyDer::from(ck.signing_key.serialize_der()));
    let fp: [u8; 32] = Sha256::digest(cert.as_ref()).into();
    Ok(Identity { cert, key, fp })
}

fn endpoint(id: &Identity, bind: SocketAddr) -> Result<quinn::Endpoint> {
    let provider = Arc::new(rustls::crypto::ring::default_provider());
    let verifier = Arc::new(AnyCertButProvePossession(provider.clone()));
    let mut sc = rustls::ServerConfig::builder_with_provider(provider.clone())
        .with_protocol_versions(&[&rustls::version::TLS13])?
        .with_client_cert_verifier(verifier.clone())
        .with_single_cert(vec![id.cert.clone()], id.key.clone_key())?;
    sc.alpn_protocols = vec![b"cv/1".to_vec()];
    let mut cc = rustls::ClientConfig::builder_with_provider(provider)
        .with_protocol_versions(&[&rustls::version::TLS13])?
        .dangerous()
        .with_custom_certificate_verifier(verifier)
        .with_client_auth_cert(vec![id.cert.clone()], id.key.clone_key())?;
    cc.alpn_protocols = vec![b"cv/1".to_vec()];

    let mut transport = quinn::TransportConfig::default();
    transport.keep_alive_interval(Some(Duration::from_secs(1)));
    transport.max_idle_timeout(Some(Duration::from_secs(5).try_into()?));
    transport.datagram_receive_buffer_size(Some(64 * 1024));
    let transport = Arc::new(transport);

    let mut server_cfg = quinn::ServerConfig::with_crypto(Arc::new(quinn::crypto::rustls::QuicServerConfig::try_from(sc)?));
    server_cfg.transport_config(transport.clone());
    let mut client_cfg = quinn::ClientConfig::new(Arc::new(quinn::crypto::rustls::QuicClientConfig::try_from(cc)?));
    client_cfg.transport_config(transport);

    let mut ep = quinn::Endpoint::server(server_cfg, bind)?;
    ep.set_default_client_config(client_cfg);
    Ok(ep)
}

fn peer_fp(conn: &quinn::Connection) -> Result<[u8; 32]> {
    let id: Box<dyn Any> = conn.peer_identity().context("no peer identity")?;
    let certs = id.downcast::<Vec<CertificateDer<'static>>>().map_err(|_| anyhow::anyhow!("unexpected identity type"))?;
    Ok(Sha256::digest(certs.first().context("empty chain")?.as_ref()).into())
}

fn hex(b: &[u8]) -> String { b.iter().map(|x| format!("{x:02x}")).collect() }

#[tokio::main]
async fn main() -> Result<()> {
    let a = new_identity()?;
    let b = new_identity()?;
    let ep_a = endpoint(&a, "127.0.0.1:0".parse()?)?;
    let ep_b = endpoint(&b, "127.0.0.1:0".parse()?)?;
    let addr_b = ep_b.local_addr()?;

    let b_fp_expected = b.fp;
    let a_fp_expected = a.fp;
    let srv = tokio::spawn(async move {
        let incoming = ep_b.accept().await.context("endpoint closed")?;
        let conn = incoming.await?;
        let fp = peer_fp(&conn)?;
        anyhow::ensure!(fp == a_fp_expected, "server saw wrong client fingerprint");
        // control stream
        let (mut tx, mut rx) = conn.accept_bi().await?;
        let msg = rx.read_to_end(1024).await?;
        tx.write_all(&msg).await?;
        tx.finish()?;
        // datagrams: echo 200
        for _ in 0..200 {
            let d = conn.read_datagram().await?;
            conn.send_datagram(d)?;
        }
        conn.closed().await;
        anyhow::Ok(())
    });

    let conn = ep_a.connect(addr_b, "couple-voice.local")?.await?;
    let fp = peer_fp(&conn)?;
    anyhow::ensure!(fp == b_fp_expected, "client saw wrong server fingerprint");
    println!("mutual TLS ok; server fp {}…  client fp {}…", &hex(&fp)[..16], &hex(&a.fp)[..16]);
    println!("max datagram size: {:?}", conn.max_datagram_size());

    let (mut tx, mut rx) = conn.open_bi().await?;
    tx.write_all(b"{\"t\":\"hello\"}\n").await?;
    tx.finish()?;
    let echo = rx.read_to_end(1024).await?;
    println!("stream echo: {}", String::from_utf8_lossy(&echo).trim());

    let mut worst = Duration::ZERO;
    let mut total = Duration::ZERO;
    for i in 0..200u32 {
        let t0 = Instant::now();
        conn.send_datagram(Bytes::copy_from_slice(&i.to_le_bytes()))?;
        let d = conn.read_datagram().await?;
        let dt = t0.elapsed();
        anyhow::ensure!(d.as_ref() == i.to_le_bytes(), "datagram mismatch");
        worst = worst.max(dt); total += dt;
        tokio::time::sleep(Duration::from_millis(2)).await;
    }
    println!("datagram round trip over loopback: mean {:?} worst {:?}; quinn rtt {:?}", total / 200, worst, conn.rtt());
    let mut ekm = [0u8; 32];
    conn.export_keying_material(&mut ekm, b"cv-test", b"").map_err(|_| anyhow::anyhow!("ekm failed"))?;
    println!("exporter ok: {}…", &hex(&ekm)[..16]);
    conn.close(0u32.into(), b"done");
    srv.await??;
    ep_a.wait_idle().await;

    // mDNS: API compile check + best-effort run
    match mdns_sd::ServiceDaemon::new() {
        Ok(mdns) => {
            let ty = "_couplevoice._udp.local.";
            let props = [("v", "1"), ("id", "0123456789abcdef"), ("name", "Probe PC")];
            let info = mdns_sd::ServiceInfo::new(ty, "Probe PC 0123", "probe-pc.local.", "", 47800, &props[..])?.enable_addr_auto();
            let fullname = info.get_fullname().to_string();
            match mdns.register(info) { Ok(()) => println!("mdns registered {fullname}"), Err(e) => println!("mdns register failed: {e}") }
            let rx = mdns.browse(ty)?;
            let deadline = Instant::now() + Duration::from_secs(3);
            let mut resolved = false;
            while Instant::now() < deadline {
                match tokio::time::timeout(Duration::from_millis(500), rx.recv_async()).await {
                    Ok(Ok(mdns_sd::ServiceEvent::ServiceResolved(svc))) => {
                        println!("mdns resolved: {} port {} addrs {:?} id={:?}", svc.fullname, svc.port, svc.addresses, svc.txt_properties.get_property_val_str("id"));
                        resolved = true; break;
                    }
                    Ok(Ok(_)) => {}
                    _ => {}
                }
            }
            if !resolved { println!("mdns: no resolve within 3 s (expected in a container without multicast)"); }
            let _ = mdns.shutdown();
        }
        Err(e) => println!("mdns daemon failed to start: {e}"),
    }
    Ok(())
}
```

## A3: Windows audio probe

`Cargo.toml`:

```toml
[target.'cfg(windows)'.dependencies]
cpal = "0.18.2"
windows = { version = "0.62", features = ["Win32_Foundation", "Win32_Media_Audio", "Win32_Media_Audio_Endpoints", "Win32_System_Com", "Win32_System_Com_StructuredStorage", "Win32_System_Variant", "Win32_Devices_FunctionDiscovery", "Win32_UI_Shell_PropertiesSystem"] }
windows-core = "0.62"
```

`src/main.rs`:

```rust
#[cfg(not(windows))]
fn main() { println!("windows only"); }

#[cfg(windows)]
mod win {
    use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
    use std::str::FromStr;
    use windows::Win32::Media::Audio::Endpoints::IAudioEndpointVolume;
    use windows::Win32::Media::Audio::{IMMDeviceEnumerator, MMDeviceEnumerator};
    use windows::Win32::System::Com::{CLSCTX_ALL, COINIT_MULTITHREADED, CoCreateInstance, CoInitializeEx};
    use windows_core::HSTRING;

    /// Endpoint volume of a WASAPI endpoint, addressed by the endpoint id string that
    /// cpal's `DeviceId` carries on Windows.
    pub struct EndpointVolume(IAudioEndpointVolume);

    impl EndpointVolume {
        pub fn open(endpoint_id: &str) -> windows::core::Result<Self> {
            unsafe {
                // S_FALSE / RPC_E_CHANGED_MODE are fine here: COM is usable either way.
                let _ = CoInitializeEx(None, COINIT_MULTITHREADED);
                let enumerator: IMMDeviceEnumerator = CoCreateInstance(&MMDeviceEnumerator, None, CLSCTX_ALL)?;
                let device = enumerator.GetDevice(&HSTRING::from(endpoint_id))?;
                let vol: IAudioEndpointVolume = device.Activate(CLSCTX_ALL, None)?;
                Ok(Self(vol))
            }
        }
        pub fn level_db(&self) -> windows::core::Result<f32> { unsafe { self.0.GetMasterVolumeLevel() } }
        pub fn level_scalar(&self) -> windows::core::Result<f32> { unsafe { self.0.GetMasterVolumeLevelScalar() } }
        pub fn set_level_scalar(&self, v: f32) -> windows::core::Result<()> {
            unsafe { self.0.SetMasterVolumeLevelScalar(v.clamp(0.0, 1.0), std::ptr::null()) }
        }
        pub fn range_db(&self) -> windows::core::Result<(f32, f32, f32)> {
            let (mut min, mut max, mut step) = (0.0f32, 0.0f32, 0.0f32);
            unsafe { self.0.GetVolumeRange(&mut min, &mut max, &mut step)?; }
            Ok((min, max, step))
        }
        pub fn muted(&self) -> windows::core::Result<bool> { unsafe { Ok(self.0.GetMute()?.as_bool()) } }
    }

    pub fn run() -> Result<(), Box<dyn std::error::Error>> {
        let host = cpal::default_host();
        for dev in host.input_devices()? {
            let id = dev.id()?;
            let desc = dev.description()?;
            let cfg = dev.default_input_config()?;
            println!("{} | {} | {} ch {} Hz {:?}", id, desc.name(), cfg.channels(), cfg.sample_rate(), cfg.sample_format());
            // DeviceId round-trips through its string form, so it can be stored in config.json
            let id2 = cpal::DeviceId::from_str(&id.to_string())?;
            let _same = host.device_by_id(&id2);
        }
        let mic = host.default_input_device().ok_or("no input device")?;
        let cfg = mic.default_input_config()?;
        let channels = cfg.channels() as usize;
        let stream_cfg = cpal::StreamConfig { channels: cfg.channels(), sample_rate: cfg.sample_rate(), buffer_size: cpal::BufferSize::Default };
        let input = mic.build_input_stream(
            stream_cfg,
            move |data: &[f32], _info: &cpal::InputCallbackInfo| {
                let _frames = data.len() / channels;
            },
            |err: cpal::Error| eprintln!("capture error: {err}"),
            None,
        )?;
        input.play()?;

        // render to the virtual cable at 48 kHz stereo regardless of its configured format
        let cable = host.output_devices()?.find(|d| d.description().map(|x| x.name().contains("CABLE Input")).unwrap_or(false));
        if let Some(cable) = cable {
            let out_cfg = cpal::StreamConfig { channels: 2, sample_rate: 48_000, buffer_size: cpal::BufferSize::Default };
            let output = cable.build_output_stream(
                out_cfg,
                move |data: &mut [f32], _info: &cpal::OutputCallbackInfo| { data.fill(0.0); },
                |err: cpal::Error| eprintln!("render error: {err}"),
                None,
            )?;
            output.play()?;
        }

        // loopback capture: an input stream built on a render endpoint
        let spk = host.default_output_device().ok_or("no output device")?;
        let lcfg = spk.default_output_config()?;
        let loopback = spk.build_input_stream(
            cpal::StreamConfig { channels: lcfg.channels(), sample_rate: lcfg.sample_rate(), buffer_size: cpal::BufferSize::Default },
            move |_data: &[f32], _info: &cpal::InputCallbackInfo| {},
            |err: cpal::Error| eprintln!("loopback error: {err}"),
            None,
        )?;
        loopback.play()?;

        let wasapi_id = mic.id()?.to_string();
        println!("id string as stored: {wasapi_id}");
        Ok(())
    }

    pub fn volume(endpoint_id: &str) -> windows::core::Result<()> {
        let v = EndpointVolume::open(endpoint_id)?;
        println!("{} dB, scalar {}, range {:?}, muted {}", v.level_db()?, v.level_scalar()?, v.range_db()?, v.muted()?);
        v.set_level_scalar(v.level_scalar()?)
    }
}

#[cfg(windows)]
fn main() {
    if let Err(e) = win::run() { eprintln!("{e}"); }
    let _ = win::volume("{0.0.1.00000000}.{00000000-0000-0000-0000-000000000000}");
}
```
