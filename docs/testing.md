# Verification and limitations

## What was exercised

The original Linux and Windows implementations were tested manually with a phone. Both sign-ins were reported working. On Linux the signed-in client also reached its connected screen. The release includes additional validation and packaging changes. The final archives were tested with artificial account data. No live credentials are needed for any of the repeatable tests.

| Check | Result |
| --- | --- |
| GTK unit tests | 959 passed, including 38 QR cases. One existing demo skipped because it requires libadwaita 1.7. |
| Packaged GTK launcher | The installed app loaded the overlay. A simulated phone approval reached the native authenticated callback after explicit confirmation. |
| Windows authentication suite | 42 passed. Includes cancellation, timeouts, rate limiting, rejected identities and concurrent sign-in. |
| Windows profile fixture | 28 checks passed under Wine, including a protected settings round trip and rejection of changed or invalid profiles. |
| Windows Forms companion | A simulated sign-in under Wine stored the fixture session only after account confirmation. |
| Release builds | Compared SHA-256 digests after building the helper and overlay again in a separate directory. |

The tests produced upstream deprecation, package and compiler warnings. A Wine test cannot establish native Windows data protection behavior. The optional WinUI source has not been built end to end. Login persistence after reboot, VPN routing and leak protection have not been independently evaluated.

## Run the tests

Prepare the full upstream trees as described in [the build guide](build.md). Tests for the GTK app need the upstream Python and system dependencies, the QR renderer, pytest and an isolated graphical session. Use a disposable home and private session bus. On Linux with Xvfb installed, run the following from the project root.

```sh
cd build/linux
test_home=$(mktemp -d)
HOME="$test_home" XDG_CONFIG_HOME="$test_home/config" XDG_CACHE_HOME="$test_home/cache" \
  XDG_DATA_HOME="$test_home/data" GSK_RENDERER=cairo \
  xvfb-run -a dbus-run-session -- python3 -m pytest -q -o addopts= tests/unit
```

For the QR cases alone, replace `tests/unit` with `tests/unit/widgets/login/test_qr_login.py`. The test transport, session store and VPN data are synthetic. Do not copy a live profile into the test directory.

Run the Windows tests from `build/windows` with the pinned SDK.

```powershell
dotnet test src/Client/Logic/Auth/ProtonVPN.Client.Logic.Auth.Tests/ProtonVPN.Client.Logic.Auth.Tests.csproj -c Release
dotnet run --project src/Client/ProtonVPN.QrLauncher.Tests/ProtonVPN.QrLauncher.Tests.csproj -c Release
```

The profile test creates a temporary fixture. Windows runs the additional data protection and file replacement checks. To cross-build these projects on Linux, pass `-p:EnableWindowsTargeting=true`. The full upstream test suite has its own dependencies and license terms, separate from the components shipped in the helper.

## Reporting problems

Include the client versions, platform, expected behavior, actual behavior and the step where it failed. Use fictional accounts and synthetic data for reproductions. Keep QR codes, selectors, tokens, credentials, profile files and raw logs private. If you suspect a session was exposed, revoke it in Proton Account before investigating.

A malware scan is a point-in-time check. An unsigned build may trigger reputation warnings. Keep platform protections enabled. Use the matching source to review or reproduce the binaries, or use the official client's built-in sign-in flow.
