#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a Linux overlay, the Windows x64 helper and their corresponding source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

from prepare import ROOT, prepare

APP = Path("src/Client/ProtonVPN.QrLauncher")
EXE = "VpnPhoneSignIn.exe"
GTK = Path("proton/vpn/app/gtk")
LOCKS = json.loads((ROOT / "windows/nuget-locks.json").read_bytes())
SOURCE = "qr-login-source.zip"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archive(path, files):
    """Use stored entries to avoid variations between zlib implementations."""
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_STORED) as out:
        for name, content in sorted(files.items()):
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError(name)
            entry = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            entry.create_system = 3
            mode = 0o755 if name.endswith("/launch") else 0o644
            entry.external_attr = (stat.S_IFREG | mode) << 16
            out.writestr(entry, content.read_bytes() if isinstance(content, Path) else content)


def collect_sources(tmp, args):
    """Only materialize inputs used by the distributed programs, never upstream Setup/."""
    bundled = ROOT / "source"
    result = tmp / "source"
    if bundled.is_dir():
        if args.linux_repo or args.windows_repo:
            raise ValueError("Use the Git checkout to select upstream repositories")
        shutil.copytree(bundled, result)
        return result
    for system, local in (("linux", args.linux_repo), ("windows", args.windows_repo)):
        prepare(system, tmp / system, local)
    win = tmp / "windows"
    parts = {Path(p) for p in ["src/AppInstanceConstants.cs", "src/GlobalAssemblyInfo.cs",
                               "Directory.Build.props", "Directory.Packages.props",
                               "nuget.config", "LICENSE", "global.json"]}
    for lock in LOCKS:
        folder = win / Path(lock).parent
        for f in folder.rglob("*"):
            if f.suffix in (".cs", ".csproj", ".config"):
                parts.add(f.relative_to(win))
    for rel in parts:
        dst = result / "windows" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(win / rel, dst)
    for rel in ("widgets/login/qr_dialog.py", "widgets/login/login_form.py", "services/qr_login.py"):
        dst = result / "linux" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tmp / "linux" / GTK / rel, dst)
    return result


def build_exe(source, tmp, offline):
    """Compile from precisely the managed source supplied with this release."""
    root = tmp / "compile"
    shutil.copytree(source / "windows", root)
    for name, data in LOCKS.items():
        (root / name).write_text(json.dumps(data, indent=2), encoding="utf-8")
    project = APP / "ProtonVPN.QrLauncher.csproj"
    settings = ["-p:EnableWindowsTargeting=true", "-p:Deterministic=true",
                "-p:ContinuousIntegrationBuild=true", "-p:EnableSourceControlManagerQueries=false",
                "-p:EnableSourceLink=false", "-p:IncludeSourceRevisionInInformationalVersion=false",
                "-p:DebugType=none", "-p:DebugSymbols=false", f"-p:PathMap={root}=/_/src",
                "-m:1", "--nologo"]
    restore = ["dotnet", "restore", project, "--locked-mode", *settings]
    if offline:
        (tmp / "empty").mkdir()
        restore += ["--source", tmp / "empty", "-p:NuGetAudit=false"]
    subprocess.run(restore, cwd=root, check=True)
    # Framework packs are resolved by the SDK separately from PackageReference.
    cache = Path(os.environ["NUGET_PACKAGES"])
    for package, expected in json.loads((ROOT / "windows/runtime-packs.json").read_bytes()).items():
        if sha((cache / package).read_bytes()) != expected:
            raise ValueError(f"Unexpected NuGet runtime or targeting pack: {package}")
    subprocess.run(["dotnet", "publish", project, "-c", "Release", "-r", "win-x64",
                    "--self-contained", "true", "--no-restore", "-o", tmp / "publish",
                    *settings], cwd=root, check=True)
    manifest = root / APP / "bin/Release/net10.0-windows/win-x64/VpnPhoneSignIn.deps.json"
    return tmp / "publish" / EXE, json.loads(manifest.read_bytes())["libraries"]


def notices(libraries):
    """Preserve the exact notices from packages used by the published application."""
    cache = Path(os.environ["NUGET_PACKAGES"])
    files = {"Licenses/Apache-2.0.txt": ROOT / "LICENSES/Apache-2.0.txt"}
    lines = ["Windows dependency notices", "Matching application source: " + SOURCE, ""]
    for name, info in sorted(libraries.items()):
        if info["type"] not in ("package", "runtimepack"):
            continue
        package = name.removeprefix("runtimepack.")
        folder = cache / package.lower()
        meta = ET.parse(next(folder.glob("*.nuspec"))).getroot().find("{*}metadata")
        license_id = meta.findtext("{*}license") or "See package license"
        lines += [package, meta.findtext("{*}authors") or "", meta.findtext("{*}copyright") or "",
                  license_id, "https://www.nuget.org/packages/" + package, ""]
        prefix = "Licenses/" + package.replace("/", "-") + "/"
        for path in folder.iterdir():
            if path.is_file() and path.name.lower().startswith(
                    ("license", "licence", "third-party", "notice", "copyright")):
                files[prefix + path.name] = path
        if license_id == "MIT" and not any(
                n.lower().startswith(prefix.lower() + "license") for n in files):
            mit = (cache / "qrcoder/1.10.0/LICENSE.txt").read_text(encoding="utf-8")
            copyright_line = meta.findtext("{*}copyright") or meta.findtext("{*}authors")
            files[prefix + "LICENSE.txt"] = ("MIT License\n\n" + copyright_line +
                "\n\nPermission is hereby granted" + mit.split("Permission is hereby granted", 1)[1]).encode()
    files["Licenses/Dependencies.txt"] = "\n".join(lines).encode()
    return files


def source_archive(source, dest):
    files = {}
    for rel in ("README.md", "LICENSE", "NOTICE.md", "global.json", "linux/launch",
                "windows/nuget-locks.json", "windows/runtime-packs.json"):
        files[rel] = ROOT / rel
    for pattern in ("tools/*.py", "docs/*.md", "LICENSES/*.txt", "*/integration.patch",
                    "linux/proton/**/*.py", "linux/tests/**/*.py", "windows/src/**/*.cs",
                    "windows/src/**/*.csproj"):
        for path in ROOT.glob(pattern):
            rel = path.relative_to(ROOT)
            if set(rel.parts).isdisjoint({"bin", "obj"}):
                files[rel.as_posix()] = path
    for path in source.rglob("*"):
        rel = path.relative_to(source)
        if path.is_symlink() or not set(rel.parts).isdisjoint({"bin", "obj", ".git", "__pycache__"}):
            raise ValueError(f"Unexpected files in the release tree: {rel}")
        if path.is_file():
            files["source/" + path.relative_to(source).as_posix()] = path
    archive(dest / SOURCE, {"qr-login/" + n: f for n, f in files.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--linux-repo", type=Path)
    parser.add_argument("--windows-repo", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--offline", action="store_true", help="Require cached packages and local sources")
    args = parser.parse_args()
    if args.offline and not ((ROOT / "source").is_dir() or (args.linux_repo and args.windows_repo)):
        parser.error("--offline needs the source ZIP or both local repositories")
    dest = args.out.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        parser.error("Use an empty output directory")
    cache = Path(os.environ.get("NUGET_PACKAGES", Path.home() / ".nuget/packages"))
    os.environ["NUGET_PACKAGES"] = str(cache.resolve())
    os.environ.update(DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                      DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE="true", TZ="UTC")
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        source = collect_sources(tmp, args)
        exe, libraries = build_exe(source, tmp, args.offline)
        common = {"LICENSE.txt": ROOT / "LICENSE", "NOTICE.md": ROOT / "NOTICE.md"}
        linux = source / "linux"
        overlay = {"launch": ROOT / "linux/launch", "README.md": ROOT / "docs/linux.md",
                   "login/login_form.py": linux / "widgets/login/login_form.py",
                   "login/qr_dialog.py": linux / "widgets/login/qr_dialog.py",
                   "services/qr_login.py": linux / "services/qr_login.py", **common}
        archive(dest / "qr-login-linux.zip", {"qr-login/" + n: f for n, f in overlay.items()})
        archive(dest / "qr-login-windows-x64.zip", {
            EXE: exe, "README.md": ROOT / "docs/windows.md", **common, **notices(libraries),
            "SHA256SUMS.txt": (sha(exe.read_bytes()) + "  " + EXE + "\n").encode()})
        source_archive(source, dest)
    sums = "".join(f"{sha(p.read_bytes())}  {p.name}\n" for p in sorted(dest.glob("*.zip")))
    (dest / "SHA256SUMS").write_bytes(sums.encode())
    print(sums, end="")


if __name__ == "__main__":
    main()
