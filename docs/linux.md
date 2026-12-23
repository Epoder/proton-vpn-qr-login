# Linux · GTK sign-in

Use the desktop Proton VPN app with a supported system Python installation. This unofficial launcher loads three local modules for the lifetime of the app. It leaves installed files and the normal launcher intact.

## Start

1. Install the [official Linux app](https://protonvpn.com/download-linux) and the Python QR renderer. On Ubuntu and Linux Mint, the renderer package is `python3-qrcode`. Unlock the desktop keyring. Use your regular desktop account.
2. Extract **qr-login-linux.zip** into a directory you control. In the extracted `qr-login` directory, run `./launch --check`. If your extractor dropped the executable bit, use `chmod u+x launch` first. The check loads the sign-in modules without starting a sign-in.
3. Start with a signed-out desktop client. Quit the client from its tray menu, then run `./launch`. Quitting or signing out can disconnect an active VPN.
4. Select **Sign in with a QR code** or press **Alt+Q** on the English sign-in screen. If the bottom of the window is cut off, increase the desktop resolution. The flow was tested at 1440 × 900.
5. On your signed-in phone, use **Settings → Sign in on another device → Scan QR code** in a supported Proton app. Scan the live code on your own PC. Follow the [phone prompts](https://proton.me/support/qr-code-sign-in). Keep the code private.
6. Match the displayed account to your phone and select **Sign in** within 90 seconds. Complete any additional verification the client requests. Connect to a VPN server as usual.

## Compatibility and recovery

The tested combination is Proton VPN GTK 4.23.0, VPN API Core 7.1.0, Proton Core 0.7.4 and python3-qrcode 8.2. The public GTK 4.22.0 source has the same original login form. The launcher checks package versions and the form digest before loading code. An update may require a new port. If the check fails, use the regular Proton launcher.

- **No QR button.** Quit the existing tray process and start this launcher from the extracted directory.
- **No scanner.** Check the phone's screen lock and the available options in your signed-in Proton app.
- **Keyring error.** Unlock your desktop keyring. The receiver refuses the plaintext JSON backend.
- **Expired code.** Request a new one. The local scan window lasts at most nine minutes. The app normally checks for approval about every ten seconds.
- **Wrong account.** Cancel immediately. An approval can create an independent session. If you approved before cancelling or lost connectivity, review active sessions in Proton Account and revoke any unwanted sign-in.

To remove the overlay, quit the app and delete the extracted directory. To end an approved session, sign out in Proton VPN. Removing the overlay leaves the client's stored account in place.

## Source

The release includes **qr-login-source.zip** with the corresponding code, integration changes, tests and build instructions. The license is GPL-3.0-or-later. See the accompanying license and attribution files.
