# Smash QUIC Interoperability PoC

## Purpose

This directory contains an isolated proof of concept for interoperability between a Python `aioquic` server and a Unity/C# client.

The PoC is not production GameServer code. Do not import the current MessagePack UDP implementation or modify the existing game server as part of this experiment.

Parent tracking issue: [#8](https://github.com/Smash-Game/smash_demo/issues/8)  
Execution issue: [#16](https://github.com/Smash-Game/smash_demo/issues/16)

## Phase 1 decisions

### Repository placement

PoC root: `experiments/quic-poc/`

Planned layout (create each directory when its first real file is added):

```text
experiments/quic-poc/
├─ README.md
├─ server-python/       # aioquic server
├─ client-dotnet/       # .NET 10 console harness using MsQuic C# bindings
├─ client-unity/        # later: minimal Unity project / C# acceptance client
├─ certificates/        # local-only test certificates; never commit private keys
└─ reports/             # test conditions, measurements, Go / No-Go report
```

The Python and Unity clients exchange only test payloads. No production ticket issuer, Workers API, D1, Launcher IPC, game rules, or room/session allocation is included.

### Candidate comparison

| Candidate | Unity compatibility | QUIC DATAGRAM | Advantages | Risks / limitations | PoC decision |
|---|---|---|---|---|---|
| Microsoft MsQuic official C# bindings (`src/cs/lib`) | The binding project currently targets `.NET Standard 2.0/2.1`; Unity 6 supports .NET Standard 2.1 managed plug-ins. Must verify actual import/build in the selected Unity version. | MsQuic transport supports DATAGRAM; upstream generated C# bindings expose `DatagramSend` and DATAGRAM event structures; verify practical callback/send usage. | First-party Microsoft implementation; C# interop source is available; MIT-licensed upstream; avoids implementing the full QUIC transport. | Low-level/unsafe API and callbacks; native `msquic.dll` must be shipped; platform/TLS provider requirements; binding is not a Unity-specific package. | **Primary candidate for Unity integration PoC.** |
| StirlingLabs.MsQuic (`StirlingLabs.MsQuic`) | Project currently targets `.NET Standard 2.0/2.1`; technically plausible as a Unity managed plug-in, subject to Unity import and dependency tests. | Project describes cross-platform datagram support. | Higher-level wrapper around MsQuic; targets .NET Standard; NuGet distribution. | Third-party, small project/community; multiple dependencies and native packaging need review; maintenance and exact release compatibility must be checked before production. | **Secondary comparison candidate; do not adopt without a focused smoke test and maintenance review.** |
| `.NET System.Net.Quic` | Not a direct Unity candidate. | Public `QuicConnection` API exposes QUIC Streams, but no DATAGRAM send/receive API. | High-level official API; useful for TLS/Stream diagnostics. | Cannot meet Smash's required DATAGRAM transport. | **Diagnostic-only; excluded from full PoC acceptance.** |

### Provisional implementation direction

1. Use `aioquic` for the Python server.
2. Before Unity is installed, build a Windows x64 console harness with `.NET 10` and Microsoft's official MsQuic C# bindings. The upstream generated C# API includes `DatagramSend`, `DATAGRAM_RECEIVED`, `DATAGRAM_STATE_CHANGED`, and `DATAGRAM_SEND_STATE_CHANGED`; the PoC must still verify a usable wrapper/harness and actual interop.
3. Treat the .NET console client strictly as a transport/server interoperability harness. A passing result does not prove Unity compatibility and does not satisfy the Unity/C# acceptance criteria in Issue #16.
4. After Unity is introduced, test Microsoft's official C# bindings against the selected Unity Editor and Windows Standalone Player.
5. Keep the C# transport behind a small Smash-owned adapter interface so the underlying binding can be replaced without changing game code.
6. If direct official bindings prove too low-level or awkward in Unity, evaluate a small native C ABI shim around MsQuic. Keep that as a fallback, not an assumed requirement.
7. Keep StirlingLabs.MsQuic as a secondary candidate only. Do not add it as a production dependency during Phase 1.
8. Use `.NET System.Net.Quic` only for optional TLS/Stream diagnostics; it cannot satisfy the required DATAGRAM test.

No C# implementation has been selected for production. `System.Net.Quic` is explicitly excluded as the complete PoC client because its public API does not expose QUIC DATAGRAM. Final selection is gated on Unity Editor + Windows Player tests for QUIC v1, TLS 1.3 certificate validation, Stream, and DATAGRAM.

### Pre-Unity .NET harness scaffold (2026-12-09)

The first Windows x64 .NET 10 harness scaffold is now present in `client-dotnet/`.

- The official Microsoft C# binding source is vendored from the immutable `microsoft/msquic` tag `v2.6.4`, with its MIT license and source provenance retained.
- The binding project targets `.NET Standard 2.1`; this keeps the managed assembly target aligned with the later Unity compatibility investigation.
- The harness references Microsoft's `Microsoft.Native.Quic.MsQuic.Schannel` NuGet package at `2.6.4` for the native Windows library.
- The first executable gate only calls `MsQuic.Open()` and `MsQuic.Close()` to confirm native library loading and API initialization.
- This is a source/project scaffold only. It has not yet been restored, compiled, or run on the development workstation. No connection, certificate validation, Stream, or DATAGRAM behavior has been tested.

Use the steps in `client-dotnet/README.md` to run the first local build gate.

## Development environment

### Initial local test

- OS: Windows 11 Home, build 26300 (confirmed development workstation; first local baseline).
- Python: Python 3.11 or newer; the existing repository requires Python 3.11+. Use an isolated virtual environment inside this PoC.
- Python QUIC library: `aioquic` (install only in the PoC virtual environment).
- Pre-Unity C# harness: `.NET 10` LTS, Windows x64 console application using Microsoft's official MsQuic C# bindings; .NET 10 SDK 10.0.203 and runtime 10.0.7 are present in the current development environment. Keep SDK/runtime on current patches. The `System.Net.Quic` public API is Stream-only for this PoC and is not a DATAGRAM-capable substitute.
- Native/Unity candidate investigation: Visual Studio Build Tools with Desktop development with C++, Windows SDK, and a .NET SDK capable of building `.NET Standard 2.1`.
- Unity: not required for the initial .NET reference harness. When the game begins Unity integration, use the Unity Editor version selected for the game; record the exact version before creating the Unity project. Do not silently choose a new Unity version in this PoC.
- Network: begin with loopback on one Windows PC; then test two Windows devices on a LAN; only after that test remote Internet connectivity.

The Unity Editor version and the minimum supported Windows client version are not yet recorded. These must be confirmed before locking native binaries and distribution requirements.

### Windows TLS provider considerations

MsQuic's Windows Schannel configuration requires Windows 11 or Windows Server 2022 for the documented TLS 1.3 support baseline. An OpenSSL-based MsQuic build can support most Windows 10-based systems, but introduces native dependency packaging and maintenance considerations.

Therefore:
- First establish a Windows 11 local baseline.
- Do not claim Windows 10 support until the OpenSSL-based package has been built and tested on a clean Windows 10 machine.
- Package the user-mode `msquic.dll` with the application as required; do not assume it is present just because Windows has QUIC-related kernel components.
- Record the exact MsQuic release, TLS provider, architecture, and native dependencies in the PoC report.

## Security rules for the PoC

- Use a dedicated test certificate and test private key. Never reuse production keys.
- Keep private keys, PFX files, and generated secrets out of Git.
- The client must validate the server certificate chain, validity period, and expected DNS name.
- Do not use an insecure certificate-validation callback as a passing configuration.
- Use a dedicated ALPN identifier for this PoC (for example, `smash-quic-poc/1`).
- Do not send real Game Tickets. A clearly marked dummy string may be sent over a QUIC Stream to test transport only.
- Do not implement fallback to the existing unauthenticated UDP protocol.

## Phase 1 exit criteria

- [x] Isolated PoC root selected: `experiments/quic-poc/`.
- [x] Python server candidate selected: `aioquic`.
- [x] Unity/C# candidates compared at the architecture level.
- [x] Primary Unity integration candidate selected for testing: official Microsoft MsQuic C# bindings.
- [x] Pre-Unity harness target selected: Windows x64 console app on `.NET 10` LTS using Microsoft's official MsQuic C# bindings (DATAGRAM capability still requires source/API verification).
- [ ] Exact Unity Editor version recorded when Unity integration begins.
- [ ] Minimum supported Windows version decided.
- [ ] Official MsQuic release and Windows TLS provider selected for the target OS baseline.
- [x] Development OS baseline confirmed: Windows 11 Home build 26300; use Windows x64 + Schannel for the initial local PoC, subject to TLS 1.3 handshake verification.
- [ ] Verify official C# binding exposes usable DATAGRAM send/receive APIs and builds as a .NET 10 console harness.
- [ ] Confirm the official C# binding's compatibility in the selected Unity Editor.

Phase 1 is not complete until the remaining environment facts are recorded. No production library selection is implied by this provisional direction. The .NET 10 reference harness is a preparatory test tool only; it does not replace the later Unity/C# interoperability PoC.

## References

- [Microsoft MsQuic repository](https://github.com/microsoft/msquic)
- [Microsoft MsQuic C# bindings](https://github.com/microsoft/msquic/tree/main/src/cs)
- [MsQuic platform support](https://github.com/microsoft/msquic/blob/main/docs/Platforms.md)
- [MsQuic API](https://github.com/microsoft/msquic/blob/main/docs/API.md)
- [Unity .NET profile support](https://docs.unity3d.com/Manual/dotnetProfileSupport.html)
- [Unity native plug-ins](https://docs.unity3d.com/Manual/NativePlugins.html)
- [StirlingLabs.MsQuic](https://github.com/StirlingLabs/MsQuic.Net)
- [System.Net.Quic overview](https://learn.microsoft.com/dotnet/fundamentals/networking/quic/quic-overview)
- [aioquic documentation](https://aioquic.readthedocs.io/en/latest/)
- [aioquic on PyPI](https://pypi.org/project/aioquic/)

## QUIC DATAGRAM burst test (2026-12-11)

The .NET reference client now runs sequential burst phases of **10, 100, and 1,000 DATAGRAMs** after the existing QUIC/TLS/Stream checks.

### Run

1. Start the Python server from `server-python/` after installing the PoC's `aioquic` dependency:

   ```powershell
   python .\server.py
   ```

2. In another terminal, run the Windows x64 .NET client from `client-dotnet/`:

   ```powershell
   dotnet run --project .\Smash.Quic.Poc.csproj --configuration Release
   ```

### Test protocol and measurements

- Each client DATAGRAM carries an ASCII sequence payload: `SMASHDG1|00000000`.
- The Python server echoes the exact payload. This is an application-level response used to verify the sequence ID; it is not a QUIC transport acknowledgment.
- The client records sent count, unique response count, missing sequence IDs, duplicate responses, out-of-order responses, and unexpected payloads for each phase and in total.
- The client waits up to 15 seconds for each phase's responses and then waits up to 15 seconds for the MsQuic send-buffer tracking collection to become empty.
- The connection's `SHUTDOWN_COMPLETE` callback performs the existing final cleanup and reports whether any tracked send buffers remain.

A phase with missing, duplicate, or unexpected responses fails the client run. Out-of-order responses are measured and reported but do not independently fail the test.

**Scope limitation:** these are three unpaced burst tests (1,110 DATAGRAMs total), not the separate Issue #8 requirement of sustaining 1,000 DATAGRAMs/second for at least five minutes. They also do not yet inject packet loss, delay, or reordering, and the shutdown-race/leak path still requires runtime stress testing.
