# QR sign-in for Proton VPN

Use a signed-in phone to start a Proton VPN session on a Linux or Windows PC. The PC displays a short-lived code, the phone approves the request, and the PC asks you to confirm the account before saving it.

**Unofficial and experimental.** This project is independent of Proton AG. Both Windows clients are unsigned. They handle real account sessions and depend on the official VPN service and drivers.

## Choose a download

| Client | Release files | Before you install |
| --- | --- | --- |
| [Windows 11 x64 · WinUI](docs/winui.md) | [Integrated client](https://github.com/Epoder/proton-vpn-qr-login/releases/download/winui-v0.2.0-rc.1/qr-login-winui-x64.zip) · [Source](https://github.com/Epoder/proton-vpn-qr-login/releases/download/winui-v0.2.0-rc.1/qr-login-winui-source.zip) · [Checksums](https://github.com/Epoder/proton-vpn-qr-login/releases/download/winui-v0.2.0-rc.1/SHA256SUMS) | Adds the QR button directly to Proton VPN 5.1.10. Use an isolated test installation. Read the [installation and rollback instructions](docs/winui.md). |
| [Linux GTK](docs/linux.md) | [Overlay](https://github.com/Epoder/proton-vpn-qr-login/releases/download/v0.1.0/qr-login-linux.zip) · [Source](https://github.com/Epoder/proton-vpn-qr-login/releases/download/v0.1.0/qr-login-source.zip) · [Checksums](https://github.com/Epoder/proton-vpn-qr-login/releases/download/v0.1.0/SHA256SUMS) | Install the supported GTK client and QR renderer. Quit the tray process, then run `./launch --check` and `./launch`. |
| [Windows Forms companion](docs/windows.md) | [v0.1.0 release](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/v0.1.0) | Separate helper for Windows 10 or 11 x64. **Unresolved antivirus detection.** Read the [investigation](docs/scan-results.md). |

**Windows scan results differ by download.** VirusTotal reported zero malicious or suspicious detections on the integrated WinUI release candidate and its ZIP. Bkav flagged the v0.1.0 companion and its ZIP as `W32.Malware.133BA7B0`. Keep antivirus protection enabled and do not run a flagged copy. Compare the ZIP with the checksums for its release before extracting it. See [how to verify one file offline](docs/build.md#check-a-published-download).

The [WinUI v0.2.0-rc.1 release candidate](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/winui-v0.2.0-rc.1) passed a fresh phone sign-in test on Windows 11. The published executable displayed the connected home page and the VM had an active VPN default route. Two independent builds produced identical files. See the [test report, file hashes and scan results](docs/winui-checks.md).

## Sign in

1. Generate a fresh QR code on the PC. Keep it private.
2. In your signed-in Proton mobile app, open **Settings → Sign in on another device → Scan QR code**. Use the scanner in the app. See [Proton's guide](https://proton.me/support/qr-code-sign-in).
3. Confirm on your phone. On the PC, compare the account displayed with your own before accepting. If they differ, cancel.
4. If you used the Windows Forms companion, close it and launch Proton VPN. In the integrated clients, finish any prompts in the app. Choose a server and connect.

Only scan a code you just generated on your own computer. Never share a screenshot of a live code. If an approval was interrupted or you removed a test machine, check active sessions in Proton Account and revoke unused sessions. Deleting a program or machine cannot guarantee server-side logout.

## Review and contribute

- [Reproduce the Windows WinUI release](docs/winui.md#reproduce-the-packages)
- [Reproduce the Linux overlay and Windows Forms companion](docs/build.md)
- [How the clients handle a session](docs/design.md)
- [Test coverage, limitations and reporting problems](docs/testing.md)
- [Attribution and AI assistance](NOTICE.md)

New code and documentation are licensed under [GPL-3.0-or-later](LICENSE), following the upstream clients. Third-party dependencies retain their respective licenses. OpenAI Codex assisted with writing, reviewing and testing the modifications. A human tested phone sign-in on Linux and Windows, including a fresh pairing on the published WinUI release candidate. This project has not had an independent security audit.
