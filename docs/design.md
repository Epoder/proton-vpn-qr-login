# How sign-in works

The desktop starts a sign-in request and displays a QR code. The phone scans the code and asks the user to approve the request. Proton then issues a session to the desktop. The installed VPN client continues to manage servers, network drivers and tunnel setup.

## One attempt

1. **Check the local session.** Start only if the PC is signed out. WinUI checks the client’s authentication state and saved session. The Windows companion checks the existing profile and client mutex. Linux checks the app's SSO state and refuses its plaintext file keyring.
2. **Display a fresh challenge.** Create the challenge over the Proton API. The phone needs a protocol version, user code, empty payload-key field and client identifier. The polling selector stays with the receiver. All three implementations reject pairing URLs and sessions supplied by other applications.
3. **Wait for the phone.** The desktop normally polls every ten seconds. Only the expected pending response keeps the attempt open. The scan window lasts at most nine minutes. An expired code cannot authorize a later retry.
4. **Identify the account.** Check the approval for required session fields, reject an unexpected payload or an additional two-factor challenge, and fetch the account identity with the new session. The user IDs must match. Reject empty, excessively long or ambiguous account labels.
5. **Confirm on the PC.** Clear the QR and display the account. The user has 90 seconds to confirm. Check the signed-out state again before committing.
6. **Hand off.** Linux transfers the session to the VPN client for keyring storage and normal account setup. WinUI uses the running client’s settings and completes its normal login flow. The Windows Forms companion stages the approved fields separately, checks for a changed profile and replaces the settings file while the client is closed.

The phone can approve before the PC receives the session. If cancellation happens before the PC has credentials, the PC cannot revoke that session. After receipt, cancellation and errors trigger best-effort cleanup. Network loss, a crash or malformed data may prevent revocation. Check active sessions in Proton Account if the outcome is uncertain.

## Code map

| Path | Responsibility |
| --- | --- |
| [Linux service](../linux/proton/vpn/app/gtk/services/qr_login.py) | Pending requests, account match, confirmation, SSO initialization and cleanup |
| [GTK dialog](../linux/proton/vpn/app/gtk/widgets/login/qr_dialog.py) | In-memory QR rendering, cancellation, timeout, retry and GTK callbacks |
| [Linux launcher](../linux/launch) | Verify installed versions and login form before adding three local modules to the current process |
| [Windows receiver](../windows/src/Client/Logic/Auth/ProtonVPN.Client.Logic.Auth/QrSignIn.cs) | HTTPS requests with upstream certificate pins, identity checks and handoff |
| [Companion](../windows/src/Client/ProtonVPN.QrLauncher/PhoneForm.cs) | Windows Forms flow and account confirmation |
| [Profile adapter](../windows/src/Client/ProtonVPN.QrLauncher/Profile.cs) | Inspect a signed-out profile, stage new fields, recheck and commit atomically |
| [WinUI view](../windows/src/Client/ProtonVPN.Client/UI/Login/Pages/SignInPageView.Qr.cs) | Show and clear the QR image, request confirmation and display fixed diagnostic labels |
| [Windows integration](../windows/integration.patch) | Connect the WinUI page to the existing authentication and settings code |

Each platform's `integration.patch` changes the existing upstream files. The adjacent source directories contain new files. On Linux, only the GTK main thread touches widgets. A retry gets a new confirmation future so callbacks from a cancelled attempt cannot take over the new dialog. Windows passes cancellation tokens through the HTTP requests and confirmation task.

## Protocol references

The mobile clients define the format and the approval workflow. See Proton's [Android generator](https://github.com/ProtonMail/protoncore_android/blob/1b87f94ebfdfaf5e67145e8668efc52dbb931e0b/device-migration/domain/src/main/kotlin/me/proton/core/devicemigration/domain/usecase/GenerateEdmCode.kt), [Android polling code](https://github.com/ProtonMail/protoncore_android/blob/1b87f94ebfdfaf5e67145e8668efc52dbb931e0b/device-migration/domain/src/main/kotlin/me/proton/core/devicemigration/domain/usecase/PullEdmSessionFork.kt) and [iOS decoder](https://github.com/ProtonMail/protoncore_ios/blob/5dca80c5d2a337c5ab4cc7de27b1dc88350f4475/libraries/Login/Sources/Services/UseCases/DecodeSignInQRCode.swift). Server behavior and the desktop clients' internal interfaces can change.
