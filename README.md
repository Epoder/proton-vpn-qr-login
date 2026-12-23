# QR sign-in for Proton VPN

Use a signed-in phone to start a Proton VPN session on a Linux or Windows PC. The PC displays a short-lived code, the phone approves the request, and the PC asks you to confirm the account before saving it.

**Unofficial and experimental.** This project is independent of Proton AG. It handles real sign-in sessions and relies on internal client interfaces. Review the code and compatibility notes before using it. The Windows helper is unsigned.

## Release status

> **Windows antivirus warning**
>
> Bkav reported `W32.Malware.133BA7B0` for both the unsigned Windows helper and its ZIP. The detection remains unresolved. Keep antivirus protection enabled and do not run a flagged copy. Review the [scan results and investigation](docs/scan-results.md).

The [v0.1.0 prerelease](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/v0.1.0) includes the Linux overlay, the Windows x64 companion, corresponding source and checksums.

The [WinUI v0.2.0-rc.1 prerelease](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/winui-v0.2.0-rc.1) adds the QR button directly to the Windows client. It restored a phone-approved session and opened the connected home page in an isolated Windows 11 test. The original phone approval took place on an earlier build. See the [WinUI test and scan report](docs/winui-checks.md) for the exact coverage.

## Choose a download

Download from [Releases](https://github.com/Epoder/proton-vpn-qr-login/releases). Compare the ZIP's SHA-256 with the published **SHA256SUMS** before extracting it. Build instructions and matching source are available for each release.

| Platform | Download | How to start |
| --- | --- | --- |
| [Linux GTK](docs/linux.md) | `qr-login-linux.zip` | Install the supported GTK client and Python QR renderer. Quit the tray process. Run `./launch --check`, then `./launch`. |
| [Windows 11 x64, integrated WinUI](docs/winui.md) | `qr-login-winui-x64.zip` | Use a separate test installation of Proton VPN 5.1.10. Review the [installation and rollback instructions](docs/winui.md). The matching source is `qr-login-winui-source.zip`. |
| [Windows 10 or 11 x64](docs/windows.md) | `qr-login-windows-x64.zip` | The Windows Forms companion targets Proton VPN 5.1.10. Review the [unresolved detection](docs/scan-results.md) first. |
| [Source and build tools](docs/build.md) | `qr-login-source.zip` | Includes the managed helper source, Linux overlay, tests, integration changes and dependency locks. |

The Linux and WinUI builds add a button to the app’s sign-in screen. The Windows Forms companion runs separately. The Windows downloads are unsigned and use the VPN service and drivers from the official installation.

## Sign in

1. Generate a fresh QR code on the PC. Keep it private.
2. In your signed-in Proton mobile app, open **Settings → Sign in on another device → Scan QR code**. Use the scanner in the app. See [Proton's guide](https://proton.me/support/qr-code-sign-in).
3. Confirm on your phone. On the PC, compare the account displayed with your own before accepting. If they differ, cancel.
4. If you used the Windows Forms companion, close it and launch Proton VPN. In the integrated clients, finish any prompts in the app. Choose a server and connect.

Only scan a code you just generated on your own computer. Never share a screenshot of a live code. If an approval was interrupted or you removed a test machine, check active sessions in Proton Account and revoke unused sessions. Deleting a program or machine cannot guarantee server-side logout.

## Review and contribute

- [Build twice and compare the results](docs/build.md)
- [How the clients handle a session](docs/design.md)
- [Test coverage, limitations and reporting problems](docs/testing.md)
- [Attribution and AI assistance](NOTICE.md)

New code and documentation are licensed under [GPL-3.0-or-later](LICENSE), following the upstream clients. Third-party dependencies retain their respective licenses. OpenAI Codex assisted with writing, reviewing and testing the modifications. Human testing covered the original phone sign-in flow on both platforms. This project has not had an independent security audit.
