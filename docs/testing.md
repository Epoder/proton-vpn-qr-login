# Verification and limitations

## What was exercised

The original Linux overlay and Windows Forms companion were tested manually with a phone. Both sign-ins were reported working. The v0.1.0 packaging checks used artificial accounts. The [integrated WinUI release candidate](winui-checks.md) also passed a fresh phone sign-in and connection check on its published executable. The automated tests use no live credentials.

| Check | Result |
| --- | --- |
| GTK unit tests | 959 passed, including 38 QR cases. One existing demo skipped because it requires libadwaita 1.7. |
| Packaged GTK launcher | The installed app loaded the overlay. A simulated phone approval reached the native authenticated callback after explicit confirmation. |
| Windows authentication suite | All 42 tests passed on Windows. Cases include cancellation, timeouts, rate limiting, rejected identities and concurrent sign-in. |
| Windows profile fixture | All 28 checks passed on Windows and under Wine, including a protected settings round trip and rejection of changed or invalid profiles. |
| Windows Forms companion | A simulated sign-in under Wine stored the fixture session only after account confirmation. |
| WinUI integration | A native test window exercised the QR controls. The published client also showed the connected page after a fresh phone approval. See [WinUI](#winui). |
| v0.1.0 builds | Rebuilt from the public tag and from the corresponding source. All three ZIPs and the Windows EXE matched the published bytes. |

The tests produced upstream deprecation, package and compiler warnings. The live test checked the guest’s VPN adapter and IPv4 default route. Reboot persistence, public exit IP and leak protection remain unverified. Passing tests do not resolve the [Windows antivirus detection](scan-results.md).

## Offline release checks

Run `python3 -m unittest discover -v` from the repository root with Python 3.12 or newer. On Windows, use `python` in place of `python3`. This suite uses local fixtures and the standard library. It checks the download verifier, WinUI package comparison, documented links and scan hashes. It needs no account, client installation or network session.

The [Release checks workflow](../.github/workflows/release-checks.yml) runs the suite on pull requests and pushes to main. The GTK and Windows client suites below have separate dependencies.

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

All 38 QR cases passed with the default session bus configuration. In the restricted build environment, an unrelated tray test initially failed because D-Bus could not query AppArmor policy on a read-only filesystem. The full suite passed on a dedicated test bus with one upstream demo skipped. No host policy changes were made.

Run the Windows tests from `build/windows` with the pinned SDK.

```powershell
dotnet test src/Client/Logic/Auth/ProtonVPN.Client.Logic.Auth.Tests/ProtonVPN.Client.Logic.Auth.Tests.csproj -c Release
dotnet run --project src/Client/ProtonVPN.QrLauncher.Tests/ProtonVPN.QrLauncher.Tests.csproj -c Release
```

The profile test creates a temporary fixture. Windows runs the additional data protection and file replacement checks. To cross-build these projects on Linux, pass `-p:EnableWindowsTargeting=true`. The full upstream test suite has its own dependencies and license terms, separate from the components shipped in the helper.

## WinUI

See the [live WinUI report](winui-checks.md) for the manual test on the published client. The repeatable offline checks below use synthetic data.

The [native build instructions](winui.md) describe the integrated client. The [reproducibility workflow](../.github/workflows/winui-release.yml) uses separate Windows runners for the checkout and extracted source. It checks the SHA-256 values of the source ZIP, binary ZIP and bundled application, including the installer’s expected client digest. Run `python tests/winui/test_package.py` for seven offline tests. They cover different executables with valid checksum files, an incorrect installer digest and a misplaced map in the .NET extraction manifest. During a real build, the same check compares the manifest against every shared asset in the source tree.

The [updated Windows tests](https://github.com/Epoder/proton-vpn-qr-login/actions/runs/51382173546) passed after the QR authentication interface moved into the client assembly. The normal service contract stays unchanged.

The [Windows workflow](../.github/workflows/windows.yml) ran two independent jobs for the [WinUI release candidate](https://github.com/Epoder/proton-vpn-qr-login/actions/runs/51395058957).

- **client** builds the full patched client on Windows Server 2025 and verifies that the generated XAML includes the QR confirmation control. It then tests the authentication code and Windows data protection with a temporary profile.
- **qr-panel** opens a native WinUI window. The host uses the patched page's QR button, panel, English strings and event handlers. A simulated service returns an offline image and a fictional account. The test checks rendering, cancellation, timeout, retry and cleanup. It verifies that the page hides service exception details, clears the QR image before showing the account, discards a declined identity and accepts a subsequent identity only after a click on the PC. An existing session must show a fixed explanation and hide the retry button.

This test substitutes the surrounding page and service. It does not exercise a live phone approval inside the complete WinUI client, install a driver or establish a VPN tunnel. The EXE in v0.1.0 is the separate Windows Forms companion.

To repeat both jobs, run **Windows client checks** from the Actions tab of a GitHub repository with the workflow enabled. For the panel alone, use the main branch on Windows x64 with the pinned SDK and the Windows build tools required by the upstream client. Prepare a fresh `build/windows` tree as described in [the build guide](build.md), then run these PowerShell commands from the project root in an interactive desktop session.

```powershell
python tests/winui/prepare.py build/windows build/smoke
if ($LASTEXITCODE) { throw 'Failed to prepare WinUI controls' }
dotnet build build/smoke/Smoke.csproj -c Release -p:Platform=x64 -r win-x64 -o build/app -m:1
if ($LASTEXITCODE) { throw 'Failed to build WinUI test host' }
Push-Location build/app
try {
    Remove-Item smoke-result.txt -ErrorAction SilentlyContinue
    $app = Start-Process ./Smoke.exe -PassThru -WorkingDirectory $PWD
    if (!$app.WaitForExit(60000)) {
        $app.Kill()
        throw 'WinUI test timed out'
    }
    $result = Get-Content smoke-result.txt -Raw -ErrorAction Stop
    if ($app.ExitCode -ne 0 -or $result -notmatch '^PASS:') { throw "Test failed. $result" }
    $result
} finally {
    Pop-Location
}
```

## Reporting problems

Include the client versions, platform, expected behavior, actual behavior and the step where it failed. Use fictional accounts and synthetic data for reproductions. Follow the [privacy and security guidance](../SECURITY.md) before posting an issue.

A malware scan is a point-in-time check. An unsigned build may trigger reputation warnings. Keep platform protections enabled. Use the matching source to review or reproduce the binaries, or use the official client's built-in sign-in flow.
