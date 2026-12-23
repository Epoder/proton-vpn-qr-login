# WinUI release checks

**WinUI v0.2.0-rc.1 restored a real phone-approved session and opened the connected home page.** Windows UI Automation found the main page and an enabled Disconnect button. The guest had an active Proton VPN adapter with an IPv4 default route. There were no new XAML parsing or missing-directory exceptions during startup.

The original phone approval took place on an earlier build. That client recorded a signed-in session but placed the map data and icons outside the folder used by the home page. A failed page load left the sign-in form visible. The client refused to start a second pairing while a session existed. The test preserved this session across the update. A new live pairing from start to finish on the release binary, external IP checks and leak testing remain unverified.

The corrected build uses the same asset layout as Proton’s installer. A build check compares the .NET extraction manifest with the source tree. An additional byte comparison of the final EXE matched all 435 shared assets. If an existing session blocks pairing, the sign-in page explains what happened and hides **Try again**.

The integrated Windows client is an experimental modification of Proton VPN 5.1.10 for Windows x64. These results cover the native client. [The Windows Forms companion has separate results and an unresolved Bkav warning](scan-results.md).

## Build and installation

- The [build workflow](https://github.com/Epoder/proton-vpn-qr-login/actions/runs/51395059047) built from [the tested commit](https://github.com/Epoder/proton-vpn-qr-login/tree/ecefd14c9780c280d0de49a7f78d063b292cf05b) on two fresh Windows Server 2025 runners. The second runner compiled the source in the extracted ZIP. See [how to reproduce and compare the files](winui.md#reproduce-the-packages).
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

ClamAV 1.5.5 detected no infections in the EXE, binary ZIP or source ZIP. The source archive was scanned locally. Its SHA-256 is `6aeaf3a812957512abe969e62c891f06de7175d8f1ce9f80bd7f29a931e38296`. We compared the two Windows builds byte for byte and recreated both ZIPs locally using the same inputs and the verified Windows executable. Matching files and scan reports cannot establish that software is safe.

Bkav still flags the [v0.1.0 Windows Forms companion and its ZIP](scan-results.md). The vendor review request disclosed AI assistance. No correction has been confirmed.
