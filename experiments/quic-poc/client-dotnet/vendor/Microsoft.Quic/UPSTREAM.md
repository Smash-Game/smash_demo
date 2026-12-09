# Upstream source provenance

- Project: https://github.com/microsoft/msquic
- Source tag: `v2.6.4`
- Source directory: `src/cs/lib`
- License: MIT; see `LICENSE`.
- Native runtime package: `Microsoft.Native.Quic.MsQuic.Schannel` version `2.6.4`.

The C# source files in this directory are copied from the upstream tag without intended functional modifications. The local project file targets .NET Standard 2.1 so the same managed binding can be referenced by the .NET 10 harness and evaluated later as a Unity managed plug-in.

When updating, compare the complete upstream C# library directory and its build metadata, then update the source and native package versions as a reviewed pair.
