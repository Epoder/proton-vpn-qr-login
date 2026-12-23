#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check release artifacts without starting the VPN client or the companion."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import stat
import zipfile

LINUX = "qr-login-linux.zip"
WINDOWS = "qr-login-windows-x64.zip"
SOURCE = "qr-login-source.zip"
EXE = "VpnPhoneSignIn.exe"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(content):
    return hashlib.sha256(content).hexdigest()


def verify(root):
    sums = (root / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    expected = {LINUX, WINDOWS, SOURCE}
    require(len(sums) == len(expected), "Wrong checksum count")
    for line in sums:
        checksum, name = line.split("  ", 1)
        require(name in expected, "Unexpected or repeated filename")
        expected.remove(name)
        path = root / name
        require(digest(path.read_bytes()) == checksum, f"Checksum mismatch: {name}")
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            require(names == sorted(set(names)), "Unsorted or duplicate members")
            for item in archive.infolist():
                member = PurePosixPath(item.filename)
                require(not member.is_absolute() and ".." not in member.parts and
                        "\\" not in item.filename and ":" not in item.filename, "Unsafe filename")
                require(stat.S_ISREG(item.external_attr >> 16), "Unexpected file type")
                require(item.date_time == (2000, 1, 1, 0, 0, 0), "Unexpected timestamp")
                require(not (set(member.parts) & {".git", "obj", "bin", "__pycache__"}), "Build residue")
            require(archive.testzip() is None, "Damaged archive")
            if name == LINUX:
                require(archive.getinfo("qr-login/launch").external_attr >> 16 & 0o111,
                        "Linux launcher is not executable")
                for member in names:
                    if member.endswith((".py", "/launch")):
                        compile(archive.read(member), member, "exec")
            elif name == WINDOWS:
                binary = archive.read(EXE)
                require(binary.startswith(b"MZ"), "Missing PE header")
                require(archive.read("SHA256SUMS.txt") == f"{digest(binary)}  {EXE}\n".encode(),
                        "Windows executable digest mismatch")
                require("Licenses/Dependencies.txt" in names, "Missing third-party notices")
                print(digest(binary), EXE)
            else:
                for member in ("LICENSE", "tools/build.py", "windows/nuget-locks.json",
                               "source/linux/services/qr_login.py",
                               "source/windows/src/Client/ProtonVPN.QrLauncher/Program.cs"):
                    require("qr-login/" + member in names, "Missing source file " + member)
        print(checksum, name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=Path("dist"))
    verify(parser.parse_args().directory)
