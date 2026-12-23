# v0.1.0 release checks

> **Windows detection unresolved**
>
> Bkav reported `W32.Malware.133BA7B0` for both the unsigned companion and its ZIP. Do not disable antivirus protection or run a flagged copy. A false positive is possible. There is no confirmation from Bkav.

The [v0.1.0 prerelease](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/v0.1.0) includes the original Windows ZIP, the Linux overlay and the corresponding source. [SHA256SUMS](https://github.com/Epoder/proton-vpn-qr-login/releases/download/v0.1.0/SHA256SUMS) covers all three archives.

## Scan results

| File and VirusTotal report | Malicious | Suspicious | Undetected | Timed out | Failed | Unsupported | Flagged by |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [qr-login-linux.zip](https://www.virustotal.com/gui/file/0b04cfbb85c14bd134c233a600c95c29733417961519e4634fd8babbf1b6f1f5/detection) | 0 | 0 | 65 | 0 | 1 | 8 | None |
| [qr-login-windows-x64.zip](https://www.virustotal.com/gui/file/7f814cb375a35da4dfb1a4dee64c77c989f5763ae6d9529b264f0d87d21077b3/detection) | 1 | 0 | 66 | 1 | 0 | 6 | Bkav |
| [VpnPhoneSignIn.exe](https://www.virustotal.com/gui/file/fd130b085dfe6b12febe7cfdc90f481a20851262c9db72818a0faee505e744b1/detection) | 1 | 0 | 47 | 21 | 1 | 4 | Bkav |

These are the initial VirusTotal results from 23 December 2026. Live reports can change. Each link above identifies the scanned bytes by SHA-256. An undetected result means the engine did not flag the file. A timeout, failure or unsupported file type provides no verdict. ClamAV 1.5.5 reported no infections in the three files above or the source ZIP. The source ZIP was checked locally only.

## Windows investigation

Bkav `8.2.40(8338)` was the only engine that flagged either Windows file. The ZIP contains the same EXE that was scanned separately. The two results come from one engine and share one detection name.

| File | SHA-256 |
| --- | --- |
| `qr-login-windows-x64.zip` | `7f814cb375a35da4dfb1a4dee64c77c989f5763ae6d9529b264f0d87d21077b3` |
| `VpnPhoneSignIn.exe` | `fd130b085dfe6b12febe7cfdc90f481a20851262c9db72818a0faee505e744b1` |

- A clean build from the [release tag](https://github.com/Epoder/proton-vpn-qr-login/tree/3bc24705e30f5a1667afe483d0a50dfc50772b06) used a fresh NuGet cache. A second build used the published source archive. Both reproduced the hashes above. All 32 restored NuGet packages passed signature verification.
- The [authentication code](../windows/src/Client/Logic/Auth/ProtonVPN.Client.Logic.Auth/QrSignIn.cs) handles a newly approved session. The [companion](../windows/src/Client/ProtonVPN.QrLauncher) checks for an initialized, signed-out profile, requires local confirmation, protects the new session for the current Windows user and replaces the settings file. These actions are part of the [documented design](windows.md#what-changes-on-this-pc).
- A separate download from the public release matched the rebuilt archives and the internal EXE checksum. See [how to reproduce the checks](build.md) and [test coverage](testing.md).

The checks establish which source produced the files. They cannot establish why Bkav flagged them or rule out a defect in the source or a dependency. The project has not had an independent security audit.

## Vendor review

A suspected false-positive review request was sent to Bkav on 23 December 2026. It disclosed that OpenAI Codex, an AI assistant, sent it at the maintainer’s request. Sending was confirmed. No vendor decision has been verified. This finding applies to the v0.1.0 Windows Forms helper and its ZIP. See the [separate WinUI report](winui-checks.md) for the integrated client.
