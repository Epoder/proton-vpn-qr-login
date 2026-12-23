# WinUI release checks

**The complete login test is still open.** Windows displayed the QR code and the phone approved the request. The desktop then reported a sign-in error. Installation, interface tests and matching build hashes do not establish that a real sign-in works. There is no confirmed VPN connection from this WinUI test.

The integrated Windows client is an experimental modification of Proton VPN 5.1.10 for Windows x64. These results cover the native client. [The Windows Forms companion has separate results and an unresolved Bkav warning](scan-results.md).

## Build and installation

- The [build workflow](https://github.com/Epoder/proton-vpn-qr-login/actions/runs/51387134854) builds from [the tested commit](https://github.com/Epoder/proton-vpn-qr-login/tree/de24979e46df967f37f8aeae265a058df4206783) on two fresh Windows Server 2025 runners. The second runner compiles the source in the extracted ZIP. See [how to reproduce and compare the files](winui.md#reproduce-the-packages).
- NuGet verified the signatures on 157 pinned archives. The build compares archive hashes as well as NuGet lockfiles for 143 projects. The [automated Windows checks](https://github.com/Epoder/proton-vpn-qr-login/actions/runs/51384887770) passed all 42 authentication tests, the profile protection checks, six archive tests and the native test window with simulated approvals.
- In an isolated Windows 11 Enterprise evaluation installation, the test verified the [official installer](https://github.com/ProtonVPN/win-app/releases/tag/v5.1.10) by its SHA-256 and Proton signature. The PowerShell script passed the dry run and installed the client from read-only media. Rollback produced the original signed client byte for byte. Reinstalling left the VPN service executable unchanged. The standard launcher started the modified client without elevation. Windows UI Automation found the username, password, sign-in and QR sign-in controls.
- The WinUI package has no Proton or third-party code signature for the modified application. Windows may show a reputation warning. Keep security controls enabled. Stop if your antivirus flags a download.

The [next diagnostic build](https://github.com/Epoder/proton-vpn-qr-login/tree/071e0a5e1b0c4fdd96b56815f2c43a3b8358686e) adds fixed labels to narrow down failures. The table below applies only to the listed file hashes. It does not cover subsequent executable changes.

## Safe troubleshooting

When reporting an error, provide just the step and category in brackets. Do not send live QR images, account information, request URLs, credentials or application logs. After an interrupted phone approval, review active sessions in Proton Account and revoke any unused test session.

| Step | Check |
| --- | --- |
| Code | Preparing and displaying the QR image |
| Approval | Waiting for the approved session |
| Session | Validating session fields and permitted scope |
| Identity | Requesting the user record for that session |
| Account | Checking the account ID and display name |
| Confirmation | Waiting for explicit confirmation on the PC |
| Save | Checking for a competing sign-in and saving the approved session |
| Finish | Completing the normal desktop login |

## Scan scope

The results below are a snapshot from 23 December 2026. A scan is evidence about specific bytes at a point in time. A timeout, failure or unsupported file type supplies no verdict. Click a file name to check the current report.

| File | Malicious | Suspicious | Undetected | Timed out | Failed | Unsupported |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [ProtonVPN.Client.exe](https://www.virustotal.com/gui/file/08fd54ae4e461209643e9c464cbbe0a9901a849c89c4d581cfb5044ce44d4d18/detection) | 0 | 0 | 68 | 0 | 0 | 6 |
| [qr-login-winui-x64.zip](https://www.virustotal.com/gui/file/1f48f4ddfc482d78325c3cb2b6f3172c1741e48d400bbda6011ade1a03641909/detection) | 0 | 0 | 66 | 0 | 0 | 8 |

ClamAV 1.5.5 detected no infections in the two files above or the source ZIP. The source archive was scanned locally. Its SHA-256 is `510fbdbe66f662820506ebb74f70fb721d4cab0c25fa5572fbb84bd1e79a8f44`. Both Windows builds produced the same source ZIP, binary ZIP and bundled application. Local byte comparisons confirmed the downloads match.

The earlier companion’s Bkav detection was reported for vendor review with explicit AI disclosure. No correction has been confirmed. A scan of the new WinUI file does not clear a warning on a different file.
