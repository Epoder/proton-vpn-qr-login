# QR sign-in safety

Only approve a code you just generated on a computer you control. A phone approval can create a session even if the desktop later shows an error. Check the account shown on the PC before selecting **Sign in**.

## Unexpected account or exposed code

1. Cancel the attempt on the PC. Decline any pending approval on the phone.
2. On a trusted device, follow [Proton’s session management instructions](https://proton.me/support/log-out-all-other-sessions). Review active sessions and revoke any unfamiliar or unused sign-in. Closing the window or deleting a test VM does not revoke a remote session.
3. If you shared a screenshot, remove it from the place where you posted it. Treat any session it may have authorized as exposed. Start a fresh attempt only after reviewing your sessions.

## Report a problem

GitHub issues are public. For an ordinary bug, include the platform, client version, release tag, last step reached and expected behavior. On WinUI, a fixed label such as `[Approval / Timeout]` is enough. Use fictional data for reproduction steps.

Never attach a live QR code, screenshot of a sign-in window, account name, pairing URL, selector, token, password, profile file or raw log. Do not send API keys. If a security concern needs a private exchange, ask the maintainer for a private reporting channel without posting the details.

## Download checks

Verify the [release files](docs/build.md#check-a-published-download) before running them. Stop if a checksum differs or your antivirus flags a file. The Windows builds are unsigned. The [WinUI scan results](docs/winui-checks.md#scan-results) and the [unresolved Windows Forms detection](docs/scan-results.md) cover different files.
