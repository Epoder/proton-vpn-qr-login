# Verify and reproduce the downloads

## Check a published download

Before extracting a ZIP, compare its SHA-256 with the checksum from the same release. The [integrated WinUI client](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/winui-v0.2.0-rc.1) and the [Linux overlay and Windows Forms companion](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/v0.1.0) have separate checksum files.

### Using built-in tools

Run the command for your platform in the download folder. Compare the full result with the line for the same file in `SHA256SUMS`. Letter case does not matter. If any digit differs, stop. The [WinUI reference hashes](winui-checks.md#files-tested) include the EXE inside the ZIP.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\qr-login-winui-x64.zip
```

```sh
sha256sum qr-login-linux.zip
```

### Using the offline verifier

From a trusted checkout of the current main branch, use Python 3.12 or newer. Keep the original file names. Replace the example paths with your downloads. On Linux, use `python3` if `python` is unavailable.

```sh
python tools/verify.py --published downloads/qr-login-winui-x64.zip
python tools/verify.py --published downloads/qr-login-linux.zip
python tools/verify.py --published extracted/ProtonVPN.Client.exe
```

To check **all** the published archives for one release, point the same command at a folder containing only its ZIPs and `SHA256SUMS`. The WinUI release has two ZIPs. The v0.1.0 release has three. Leave out GitHub’s automatically generated source snapshots. If you only need one file, use the single-file check above.

```sh
python tools/verify.py --published downloads/winui-v0.2.0-rc.1
```

The [verifier](../tools/verify.py) streams each file and compares it with a digest embedded in the script. It never extracts or runs a published download. It rejects changed files, symlinks and mixed releases. Folder mode checks the checksum list against the same embedded values before reading any ZIP. The v0.1.0 Windows Forms companion still carries a [Bkav warning](scan-results.md), even when its checksum matches.

The `--published` option was added after the release tags. It checks files against known public releases. For custom builds, use the comparison steps below or the [WinUI rebuild instructions](winui.md#reproduce-the-packages). To reproduce the WinUI release from Git, use the [exact WinUI tag](https://github.com/Epoder/proton-vpn-qr-login/tree/winui-v0.2.0-rc.1).

## Reproduce the v0.1.0 archives

The reference build runs on Linux x86-64. It produces the Linux overlay, the self-contained Windows x64 companion, their corresponding source and a checksum manifest. It does not rebuild the complete Proton VPN clients or their drivers.

Use the exact [v0.1.0 tag](https://github.com/Epoder/proton-vpn-qr-login/tree/v0.1.0) to reproduce that release. The main branch includes later documentation and WinUI tests. The release manifest covers all three published ZIPs. The verifier checks the Windows executable without running it. Review the [unresolved Bkav finding](scan-results.md).

## Requirements

- Git, Python 3.12 or later and the official **.NET SDK 10.0.405** for Linux x64. The SDK version is pinned in [global.json](../global.json) with roll-forward disabled. The release was built with Python 3.14.
- Internet access for the first restore. No GitHub token, VirusTotal key, Proton credentials or elevated privileges are needed.
- Start from a clean Git checkout at the release tag or extract the release's **qr-login-source.zip**. Use an empty output directory for each build.

## Build and compare

From the repository root or the extracted `qr-login` directory, run the following in a shell.

```sh
dotnet --version
export NUGET_PACKAGES="$(mktemp -d)"
python3 tools/build.py --out dist
python3 tools/verify.py dist
dotnet nuget verify --all "$NUGET_PACKAGES"/*/*/*.nupkg
python3 tools/build.py --out build/repeat
diff -u dist/SHA256SUMS build/repeat/SHA256SUMS
```

An empty diff means the three ZIP digests match. The verifier also checks the Windows executable inside its archive, filenames, timestamps, file modes and source contents. It does not execute the downloaded helper. The temporary NuGet directory isolates this build's dependencies for signature verification. Keep the same cache for subsequent offline builds.

To compare the result against the public release, download all three ZIPs and **SHA256SUMS** into a separate directory called `published`. Run these commands from the same directory as before.

```sh
python3 tools/verify.py published
diff -u published/SHA256SUMS dist/SHA256SUMS
```

The verifier prints the SHA-256 of the EXE inside the ZIP. Compare that with the [reported hash](https://github.com/Epoder/proton-vpn-qr-login/blob/main/docs/scan-results.md#windows-investigation). Matching digests establish byte equality with the reference. They do not determine whether the program is safe.

To build from the corresponding source without contacting GitHub, extract **qr-login-source.zip** into a new directory and run the same commands inside `qr-login`. After the NuGet cache has been populated, use `python3 tools/build.py --offline --out build/local`. Offline mode uses an empty package source with the local cache and omits the online NuGet advisory check. A missing package causes a build failure.

## Pinned inputs

| Component | Revision |
| --- | --- |
| [GTK client 4.22.0](https://github.com/ProtonVPN/proton-vpn-gtk-app/tree/cddc5d9af3a1a87d339175ca08bd1f9c2ea751f1) | `cddc5d9af3a1a87d339175ca08bd1f9c2ea751f1` |
| [Windows client 5.1.10](https://github.com/ProtonVPN/win-app/tree/52b9967ae9b196117adce7a52774dc148672b72c) | `52b9967ae9b196117adce7a52774dc148672b72c` |
| Windows targeting, host and runtime packs | 10.0.16, archive digests in [runtime-packs.json](../windows/runtime-packs.json) |
| Project references and NuGet dependencies | [37 project lock files](../windows/nuget-locks.json), restored in locked mode |

The build exports pinned Git objects to a fresh directory, applies each integration patch and adds new source files. To use local upstream Git repositories, supply `--linux-repo PATH` and `--windows-repo PATH`. Uncommitted upstream edits are ignored. The source ZIP has the prepared build inputs under `source/`. Its build uses those files directly. Edit those inputs to change a bundled build, or work from Git to change the layers and regenerate the source archive.

The Windows build maps compiler paths, disables debug files and repository metadata, and uses the SDK's deterministic compilation mode. The ZIP writer sorts members and fixes permissions and timestamps. It stores entries uncompressed to avoid compressor-version differences. The Windows single-file bundle uses the .NET SDK's compression. Different SDKs, architectures or host systems may produce different results.

## Full upstream trees

To inspect or test the integration against the full source, run these from the project root.

```sh
python3 tools/prepare.py linux build/linux
python3 tools/prepare.py windows build/windows
```

The Windows tree includes the WinUI sign-in changes. To reproduce the integrated Windows download, follow the [native WinUI build instructions](winui.md#reproduce-the-packages). That build also applies the dependency and single-file layout patches, then checks the bundled UI assets. The Windows Forms companion and the integrated client both require the official installation for the service and drivers. See [testing](testing.md) for executable checks.
