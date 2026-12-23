# WinUI QR sign-in for Windows x64

This experimental build adds **Sign in with a QR code** to the native Proton VPN 5.1.10 sign-in page. It is an independent, unsigned modification. OpenAI Codex helped write, test and document it. Neither Proton AG nor an independent auditor has certified it.

## Before installing

Use an isolated Windows 11 x64 test installation with the [official Proton VPN 5.1.10 x64 installer](https://github.com/ProtonVPN/win-app/releases/tag/v5.1.10). Keep antivirus, signature verification and Windows security protections enabled. Stop if your security software flags the download. Avoid downgrading an existing installation. Use a disposable test machine if a newer version is installed.

Installation requires administrator privileges and changes the desktop client for **all Windows users**. It replaces only the versioned `ProtonVPN.Client.exe` and keeps the original signed file beside it. The launcher, VPN service, drivers, ACLs and service authorization checks stay in place. The normal client profile and credentials are shared. Installing or restoring the program does not sign you out.

1. Download `qr-login-winui-x64.zip` and `SHA256SUMS` from the same GitHub release. Compare `Get-FileHash .\qr-login-winui-x64.zip -Algorithm SHA256` with that file. Extract to a new folder. Review `Install.ps1` before using it. The script checks the exact client hash, installed service path, file versions and Proton signatures.
2. Disconnect, sign out and exit Proton VPN from the tray in every session. In 64-bit administrator PowerShell in the extracted folder, run `.\Install.ps1 -WhatIf` to check prerequisites, then `.\Install.ps1` to install. If your policy prohibits unsigned scripts, stop. Keep the matching package for rollback.
3. Start Proton VPN from the Start menu as a normal user. Look for **Unofficial QR build**. Choose **Sign in with a QR code**. On a signed-in phone, open **Settings → Sign in on another device → Scan QR code**. See [Proton’s instructions](https://proton.me/support/qr-code-sign-in). Keep the code private and only approve the request you started.
4. Check the displayed account on the PC. Choose **Sign in** only if it matches. **Back** cancels the attempt. QR instructions are in English. You can also use the existing password form.
5. Connect, disconnect, exit and restart to check the session. Sign out after testing and revoke unused sessions in Proton Account. Deleting a VM cannot revoke an account session.

If you see **ExistingSession**, the client detected a session on this PC. Exit from the system tray and reopen Proton VPN before trying another sign-in. If the main page still fails to open, restore the original client. Share only the bracketed diagnostic label when reporting a problem. Keep QR codes, account details and logs private.

## Restore

Exit the client in all sessions. From the same package, run `.\Install.ps1 -Restore` in 64-bit administrator PowerShell. This verifies the active QR executable and original signed backup before restoring. Restore before upgrading. An official update may replace this build. If the installed version or files have changed, use the official installer to repair the installation. Never copy a backup across versions.

## Bundle layout

The standard installer moves the shared map data, icons, flags, illustrations and fonts into `ProtonVPN.Client.Common.UI/Assets`. The single-file build makes the same change before bundling. The application icon stays at `Assets/ProtonVPN.ico`. The build reads the final .NET extraction manifest and checks the paths against the source tree. Incorrect paths can prevent the home page from opening after successful authentication.

## Reproduce the packages

Use two clean Windows x64 machines with the same .NET SDK **10.0.405**, Python 3.12 or newer and access to NuGet.org. The reference workflow uses Windows Server 2025. Enable long paths and use a short extraction directory. Each build needs an unused `C:\qrbuild` directory name. Run without elevation from the root of `qr-login-winui-source.zip`.

```powershell
python winui/build.py C:/qrbuild
Get-Content C:/qrbuild/dist/SHA256SUMS
Get-FileHash C:/qrbuild/app/ProtonVPN.Client.exe -Algorithm SHA256
```

From a Git checkout the same command requires Git and fetches the pinned [ProtonVPN/win-app revision](https://github.com/ProtonVPN/win-app/tree/52b9967ae9b196117adce7a52774dc148672b72c). You can use `--upstream C:/path/to/win-app` with a local repository containing that commit. The source ZIP already contains the patched project tree under `prepared` and needs no Git fetch. The build uses a fresh NuGet cache, project locks, SHA-256 checks for all restored archives and a fixed SDK. The project keeps the upstream client version for compatibility. Changes include QR authentication, dependency updates and self-contained packaging. The .NET runtime extracts bundled content into its per-user cache at launch.

The client runs on the bundled .NET runtime. The optional C#/WinRT ahead-of-time optimizer is disabled because it assigns generated interface tables in a different order between builds. The release workflow compiles one copy from Git and a second from an extracted source ZIP on independent Windows runners.

Copy each machine's `dist` directory to a separate folder. Run `python winui/compare.py first second` to verify both ZIPs and the inner EXE. Compare with the published SHA-256 values as well. A matching build establishes byte equality. It cannot certify software safety. The packages contain the GPL license, attribution and third-party notices. Build tools, Windows components and dependencies retain their own licenses. The Proton VPN installer and VPN drivers are separate downloads.
