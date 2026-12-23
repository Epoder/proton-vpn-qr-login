# SPDX-License-Identifier: GPL-3.0-or-later
#Requires -Version 5.1
#Requires -RunAsAdministrator
[CmdletBinding(SupportsShouldProcess)]
param([switch]$Restore)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess) { throw 'Use 64-bit PowerShell.' }
$expected = '@CLIENT_SHA256@'
if ($expected -notmatch '^[0-9a-f]{64}$') { throw 'Run the script from a verified build package.' }

$base = [Environment]::GetFolderPath('ProgramFiles')
foreach ($part in 'Proton','VPN','v5.1.10') {
    $base = Join-Path $base $part
    $dir = Get-Item -LiteralPath $base -Force
    if (-not $dir.PSIsContainer -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Expected a standard Proton VPN 5.1.10 installation.'
    }
}
$client = Join-Path $base 'ProtonVPN.Client.exe'
$backup = Join-Path $base 'ProtonVPN.Client.original-5.1.10.exe'
$service = Join-Path $base 'ProtonVPNService.exe'

function Assert-RegularFile([string]$Path) {
    $entry = Get-Item -LiteralPath $Path -Force
    if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Unexpected file type at $Path"
    }
}

function Assert-ProtonFile([string]$Path) {
    Assert-RegularFile $Path
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    $version = [Diagnostics.FileVersionInfo]::GetVersionInfo($Path)
    if ($signature.Status -ne 'Valid' -or
        $signature.SignerCertificate.GetNameInfo('SimpleName', $false) -ne 'Proton AG' -or
        $version.FileMajorPart -ne 5 -or $version.FileMinorPart -ne 1 -or $version.FileBuildPart -ne 10) {
        throw "Expected an original Proton AG signed 5.1.10 executable at $Path"
    }
}

function Assert-ModifiedClient([string]$Path) {
    Assert-RegularFile $Path
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ne $expected) {
        throw "The hash does not match this QR build at $Path"
    }
}

if (Get-Process -Name 'ProtonVPN.Client' -ErrorAction SilentlyContinue) {
    throw 'Exit Proton VPN from the system tray in all sessions and try again.'
}
$installed = Get-CimInstance Win32_Service -Filter "Name='ProtonVPN Service'"
if (-not $installed -or $installed.PathName.Trim('"') -ne $service) {
    throw 'Expected the installed Proton VPN 5.1.10 service in the same folder.'
}
Assert-ProtonFile $service

if ($Restore) {
    Assert-ProtonFile $backup
    Assert-ModifiedClient $client
    if ($PSCmdlet.ShouldProcess($client, 'Restore the signed 5.1.10 client')) {
        [IO.File]::Replace($backup, $client, [System.Management.Automation.Language.NullString]::Value)
        Assert-ProtonFile $client
        Write-Host 'Original Proton VPN client restored.'
    }
} else {
    $inputFile = Join-Path $PSScriptRoot 'ProtonVPN.Client.exe'
    Assert-ProtonFile $client
    Assert-ModifiedClient $inputFile
    if (Test-Path -LiteralPath $backup) { throw 'A backup exists. Restore the earlier build first.' }
    if ($PSCmdlet.ShouldProcess($client, 'Install the unofficial unsigned QR client for all users')) {
        $stage = Join-Path $base ([IO.Path]::GetRandomFileName())
        # A copy from read-only media inherits its read-only flag. Create a
        # new file in the protected destination and stream only its contents.
        $output = [IO.File]::Open($stage, 'CreateNew', 'Write', 'None')
        try {
            try {
                $source = [IO.File]::OpenRead($inputFile)
                try { $source.CopyTo($output) } finally { $source.Dispose() }
            } finally { $output.Dispose() }
            Assert-ModifiedClient $stage
            Assert-ProtonFile $client
            [IO.File]::Replace($stage, $client, $backup)
        } finally {
            if (Test-Path -LiteralPath $stage) { [IO.File]::Delete($stage) }
        }
        Assert-ProtonFile $backup
        Assert-ModifiedClient $client
        Write-Host 'Unofficial WinUI QR client installed. Start Proton VPN normally from the Start menu.'
    }
}
