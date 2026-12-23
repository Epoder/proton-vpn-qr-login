# v0.1.0 release checks

The [v0.1.0 release](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/v0.1.0) includes the Linux ZIP, corresponding source ZIP for both platforms and a checksum manifest for the two published ZIPs. The table links to the hash-specific reports, including the withheld Windows candidates.

## Scan results

| File and VirusTotal report | Malicious | Suspicious | Undetected | Timed out | Failed | Unsupported | Flagged by |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| [qr-login-linux.zip](https://www.virustotal.com/gui/file/0b04cfbb85c14bd134c233a600c95c29733417961519e4634fd8babbf1b6f1f5/detection) | 0 | 0 | 65 | 0 | 1 | 8 | None |
| [qr-login-windows-x64.zip](https://www.virustotal.com/gui/file/7f814cb375a35da4dfb1a4dee64c77c989f5763ae6d9529b264f0d87d21077b3/detection) | 1 | 0 | 66 | 1 | 0 | 6 | Bkav |
| [VpnPhoneSignIn.exe](https://www.virustotal.com/gui/file/fd130b085dfe6b12febe7cfdc90f481a20851262c9db72818a0faee505e744b1/detection) | 1 | 0 | 47 | 21 | 1 | 4 | Bkav |

These are the initial VirusTotal analysis results for the exact release candidates. Live reports can change. A timeout, failure or unsupported file type provides no verdict. ClamAV 1.5.5 reported no infections in the three candidates or the source ZIP. The source ZIP was checked locally only. No independent audit has established the cause of the Windows detection.

The Windows files are withheld. Do not disable antivirus protections or run a flagged copy. The Windows source is available for inspection.
