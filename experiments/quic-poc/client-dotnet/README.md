# .NET 10 MsQuic reference harness

This is the first local build gate for the QUIC PoC. It verifies that the official Microsoft C# bindings compile for .NET Standard 2.1, the Windows x64 native MsQuic package is restored, and the native API can be initialized.

It does **not** connect to a server and does not yet verify TLS, QUIC Streams, or QUIC DATAGRAM.

## Pinned dependencies

- Managed C# bindings: Microsoft MsQuic source, tag [v2.6.4](https://github.com/microsoft/msquic/tree/v2.6.4/src/cs/lib), vendored under `vendor/Microsoft.Quic/`.
- Native library: `Microsoft.Native.Quic.MsQuic.Schannel` NuGet package, version `2.6.4`.
- Target: `.NET 10`, Windows x64.
- Binding target: `.NET Standard 2.1`, preserving a potential Unity managed-plugin path for later validation.

The vendored source retains Microsoft's copyright and MIT license. The upstream source tag and package versions must be updated together after reviewing the release notes and security advisories.

## Run on Windows PowerShell

From the repository root:

```powershell
Set-Location .\experiments\quic-poc\client-dotnet
dotnet restore
dotnet build .\Smash.Quic.Poc.csproj --configuration Release
dotnet run --project .\Smash.Quic.Poc.csproj --configuration Release --no-build
```

Expected output:

```text
MsQuic native library loaded.
MsQuic API v2 initialized successfully.
```

A successful run proves only native-library loading and API initialization. It is not a QUIC interoperability pass.

## Current limitations

- No client connection or certificate validation is implemented yet.
- No test certificate or private key is created or committed.
- No Python server is implemented yet.
- This harness is not a Unity compatibility test.
- Windows Schannel is the initial provider; Windows 10 support is not claimed.
