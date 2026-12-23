# WinUI release checks

**Fresh QR sign-in passed on the published [WinUI v0.2.0-rc.1 release candidate](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/winui-v0.2.0-rc.1).** The test ran on an isolated Windows 11 x64 evaluation installation with Proton VPN 5.1.10.

## Live sign-in test

1. The installed EXE matched the copy in the public ZIP. After sign-out from the earlier session, the client displayed a new QR code.
2. A human completed the phone sign-in. The client recorded a transition from signed out to signed in. Windows UI Automation found the main page and an enabled **Disconnect** button. The QR screen was gone.
3. Windows reported an active Proton VPN adapter and an IPv4 default route on it. The test ended with a confirmed sign-out and an inactive adapter.

OpenAI Codex assisted with setup, sign-out and checks of the client hash, interface controls and network state. The human tester handled the phone approval. No QR image, account identifier, session token or raw application log is included in this report. The checks cover sign-in and local connection state. They do not measure the public exit IP, DNS or IPv6 leaks, kill switch behavior or persistence across a Windows reboot.

## Files tested

| File | SHA-256 |
| --- | --- |
| `qr-login-winui-x64.zip` | `fad60f12a55b8e353438f09718d687e99a82db8a8d9b3b71454a6c44a3830654` |
| `ProtonVPN.Client.exe` inside the ZIP | `b809daa96b5e679b203d6d3c99e6ba1144b74efc4d4afca29a7aa6188ef575a8` |
| `qr-login-winui-source.zip` | `6aeaf3a812957512abe969e62c891f06de7175d8f1ce9f80bd7f29a931e38296` |

[Check a single file offline](build.md#check-a-published-download) or download [SHA256SUMS](https://github.com/Epoder/proton-vpn-qr-login/releases/download/winui-v0.2.0-rc.1/SHA256SUMS) for both archives. The [Windows Forms companion](scan-results.md) has different hashes and an unresolved Bkav warning.

## Session recovery and regression check

An earlier build saved the session but failed to open the main page. The client looked for map data and icons in a different folder from the one used by the single-file build. The release candidate restored that session and displayed the home page without new XAML or missing-directory exceptions. The fresh login test above was a separate run.

The corrected build uses the same asset layout as Proton’s installer. A build check compares the .NET extraction manifest with the source tree. An additional byte comparison of the final EXE matched all 435 shared assets. If an existing session blocks pairing, the sign-in page explains what happened and hides **Try again**.

## Build and installation

- The [reproducibility workflow](https://github.com/Epoder/proton-vpn-qr-login/actions/runs/51395059047) ran on [the tested commit](https://github.com/Epoder/proton-vpn-qr-login/tree/ecefd14c9780c280d0de49a7f78d063b292cf05b) using two fresh Windows Server 2025 runners. One runner compiled the Git checkout and the other compiled the extracted source ZIP. See [how to reproduce and compare the files](winui.md#reproduce-the-packages).
- NuGet verified the signatures on 157 pinned archives. The build compares archive hashes as well as NuGet lockfiles for 143 projects. The [automated Windows checks](https://github.com/Epoder/proton-vpn-qr-login/actions/runs/51395058957) passed all 42 authentication tests, 28 profile checks, seven archive tests and the native test window with simulated approvals.
- The isolated Windows 11 test used the [official 5.1.10 installer](https://github.com/ProtonVPN/win-app/releases/tag/v5.1.10) after checking its SHA-256 and Proton signature. The update restored the original signed client byte for byte, ran the new installer in dry-run mode, installed the client from read-only media and verified the client and backup hashes. The VPN service executable was unchanged. The updated client started without elevation.
- The WinUI package has no Proton or third-party code signature for the modified application. Windows may show a reputation warning. Keep security controls enabled. Stop if your antivirus flags a download.

## Safe troubleshooting

When reporting an error, provide just the step and category in brackets when available. Do not send live QR images, account information, request URLs, credentials or application logs. After an interrupted phone approval, review active sessions in Proton Account and revoke any unused test session.

| Step | Check |
| --- | --- |
| Start | Checking the client state and requesting a fresh code |
| ExistingSession | Exit from the system tray and reopen Proton VPN. Keep the existing session private. |
| Code | Preparing and displaying the QR image |
| Approval | Waiting for the approved session |
| Session | Validating session fields and permitted scope |
| Identity | Requesting the user record for that session |
| Account | Checking the account ID and display name |
| Confirmation | Waiting for explicit confirmation on the PC |
| Save | Checking for a competing sign-in and saving the approved session |
| Finish | Completing the normal desktop login |

## Scan results

VirusTotal analyzed the exact release EXE and binary ZIP on 23 December 2026. A scan describes those bytes at that time. An unsupported format provides no verdict. Click a file name to see its current report.

| File | Malicious | Suspicious | Undetected | Timed out | Failed | Unsupported |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [ProtonVPN.Client.exe](https://www.virustotal.com/gui/file/b809daa96b5e679b203d6d3c99e6ba1144b74efc4d4afca29a7aa6188ef575a8/detection) | 0 | 0 | 68 | 0 | 0 | 6 |
| [qr-login-winui-x64.zip](https://www.virustotal.com/gui/file/fad60f12a55b8e353438f09718d687e99a82db8a8d9b3b71454a6c44a3830654/detection) | 0 | 0 | 66 | 0 | 0 | 8 |

ClamAV 1.5.5 detected no infections in the EXE, binary ZIP or source ZIP. The source ZIP was scanned locally only. We compared the two Windows builds byte for byte and recreated both ZIPs locally using the same inputs and the verified Windows executable. Matching files and scan reports cannot establish that software is safe.

At the last VirusTotal check, Bkav still flagged the [v0.1.0 Windows Forms companion and its ZIP](scan-results.md). The vendor review request disclosed AI assistance. No correction has been confirmed.
