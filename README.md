# QR sign-in for Proton VPN

Use a signed-in phone to start a Proton VPN session on a Linux or Windows PC. The PC displays a short-lived code, the phone approves the request, and the PC asks you to confirm the account before saving it.

**Unofficial and experimental.** This project is independent of Proton AG. It handles real sign-in sessions and relies on internal client interfaces. Review the code and compatibility notes before using it. The Windows helper is unsigned.

## Release status

**v0.1.0 ships the Linux package and source for both platforms.** VirusTotal reported a Bkav detection on both the Windows ZIP and the EXE. The cause is unresolved. The Windows binaries are withheld. See the [scan results and limitations](docs/scan-results.md).

## Choose a download

Download from [Releases](https://github.com/Epoder/proton-vpn-qr-login/releases). Compare the ZIP's SHA-256 with the published **SHA256SUMS** before extracting it. Build instructions and matching source are available for each release.

| Platform | Download | How to start |
| --- | --- | --- |
| [Linux GTK](docs/linux.md) | `qr-login-linux.zip` | Install the supported GTK client and Python QR renderer. Quit the tray process. Run `./launch --check`, then `./launch`. |
| [Windows 10 or 11 x64](docs/windows.md) | Source only | The companion targets client 5.1.10. Review the [scan reports](docs/scan-results.md) before evaluating the code. |
| [Source and build tools](docs/build.md) | `qr-login-source.zip` | Includes the managed helper source, Linux overlay, tests, integration changes and dependency locks. |

Linux adds a button to the GTK sign-in screen. Windows uses a separate helper. An optional WinUI integration is in the source tree. No VPN drivers or VPN service are bundled.

## Sign in

1. Generate a fresh QR code on the PC. Keep it private.
2. In your signed-in Proton mobile app, open **Settings → Sign in on another device → Scan QR code**. Use the scanner in the app. See [Proton's guide](https://proton.me/support/qr-code-sign-in).
3. Confirm on your phone. On the PC, compare the account displayed with your own before accepting. If they differ, cancel.
4. On Windows, close the helper and launch Proton VPN. On Linux, complete any further prompts in the app. Choose a server and connect.

Only scan a code you just generated on your own computer. Never share a screenshot of a live code. If an approval was interrupted or you removed a test machine, check active sessions in Proton Account and revoke unused sessions. Deleting a program or machine cannot guarantee server-side logout.

## Review and contribute

- [Build twice and compare the results](docs/build.md)
- [How the clients handle a session](docs/design.md)
- [Test coverage, limitations and reporting problems](docs/testing.md)
- [Attribution and AI assistance](NOTICE.md)

New code and documentation are licensed under [GPL-3.0-or-later](LICENSE), following the upstream clients. Third-party dependencies retain their respective licenses. OpenAI Codex assisted with writing, reviewing and testing the modifications. Human testing covered the original phone sign-in flow on both platforms. This project has not had an independent security audit.
