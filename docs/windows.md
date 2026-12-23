# Windows Forms companion · v0.1.0

Looking for the QR button **inside Proton VPN**? Use the [integrated WinUI guide](winui.md). The instructions on this page apply to the standalone `VpnPhoneSignIn.exe` only.

This is an experimental, unofficial modification of [Proton VPN for Windows 5.1.10](https://github.com/ProtonVPN/win-app/tree/52b9967ae9b196117adce7a52774dc148672b72c). It targets Windows 10 and 11 on x64. The separate helper is unsigned and has no administrator requirement. It handles a newly approved session, so only run a build you trust. You can review the patch and build it locally. Keep Windows security protections enabled.

> **Unresolved antivirus detection**
>
> Bkav reported `W32.Malware.133BA7B0` for both the [v0.1.0](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/v0.1.0) ZIP and its unsigned EXE. Do not run a flagged copy or disable protections. Review the [scan results](scan-results.md) before evaluating the helper. The instructions below describe the intended behavior.

## Use the separate sign-in window

1. Install the [official Proton VPN app](https://protonvpn.com/download-windows) and open it once. This build targets the settings format from 5.1.10. Other versions are unverified. If your app is already signed in, you can continue using it as usual. The helper refuses to replace a sign-in. Signing out may disconnect the VPN.
2. With the app signed out, quit Proton VPN from its system tray menu. Closing the window alone may leave it running.
3. Extract **qr-login-windows-x64.zip** and open **VpnPhoneSignIn.exe** as the same Windows user. Administrator privileges and a separate .NET installation are unnecessary. Leave Proton VPN closed until you finish.
4. On a phone with a screen lock, open a Proton app that is already signed in. Choose **Settings → Sign in on another device → Scan QR code**. Use the scanner in the app. Follow the prompts on your phone. [Proton’s illustrated guide](https://proton.me/support/qr-code-sign-in) covers the phone steps.
5. Check the account shown on the PC. Select **Sign in on this PC** only if it matches your account. The code lasts up to nine minutes, the app checks about every ten seconds and the confirmation lasts 90 seconds.
6. Close the helper and launch Proton VPN normally. The official client finishes loading the session, checks your VPN access and manages the connection. You can sign out there. Remove the helper by deleting the extracted folder. Removing the helper alone leaves the approved session signed in.

Only scan a code you just generated on your own PC. Never share the QR or a screenshot. If the account is unfamiliar, cancel. An approval can create a separate session even if you close the window. After receiving a session and before saving, the helper tries to revoke it on cancellation or failure. If the network drops or you approved after closing the window, check your active sessions in Proton Account and revoke any unused sign-in.

If a profile warning appears, open the official app and check its sign-in state. Then quit it completely and retry. Leave your settings files intact. If a new QR fails or your client version differs, use the built-in sign-in options. Do not disable certificate checks or other security features.

## What changes on this PC

* The companion checks for a signed-out, initialized profile and the app’s single-instance mutex. The PC obtains a new pairing directly from Proton over HTTPS using the client’s certificate pins. QR generation stays on the PC. The code contains the mobile protocol version, user code, empty payload-key field and Windows client name. The private selector stays out of the picture and the normal API request logs. No password, recovery phrase or mailbox key is requested.
* After phone approval, the PC checks the identity returned by Proton, rejects incomplete sessions and additional two-factor challenges, then asks you to confirm locally. The UI shows the verified username or email address. It never accepts a session or pairing link from a file, command line or browser.
* The companion stages just the new session using Proton’s GlobalSettings and GlobalSettingsCache. It uses Windows data protection for the current user. It checks the original file again and replaces it atomically, preserving other settings. The destination is `%LOCALAPPDATA%\Proton\Proton VPN\Storage\GlobalSettings.json`. It never decrypts an existing profile. No app binaries, services or registry entries are replaced. There is no separate token file.
* This uses the Windows client’s internal settings format. Proton may change this format or the pairing API. The companion does not support alternate routing, captive portals or interactive challenges. The new interface text is in English.

## Source and verification

The matching **qr-login-source.zip** contains the helper's managed source, dependency locks and build instructions. To check a download in PowerShell, run `Get-FileHash .\qr-login-windows-x64.zip -Algorithm SHA256` and compare the result with **SHA256SUMS** on the release page. The archive includes a separate digest for the EXE.

Running the helper leaves the installed client's UI unchanged. The [separate WinUI release candidate](https://github.com/Epoder/proton-vpn-qr-login/releases/tag/winui-v0.2.0-rc.1) passed a [fresh phone sign-in test on Windows 11](winui-checks.md#live-sign-in-test). Its executable, installation procedure and scan results are specific to that release.

Changes are licensed under GPL-3.0-or-later. See the accompanying license, attribution and third-party notices.
