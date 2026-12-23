#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check release artifacts without starting the VPN client or the companion."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import stat
import sys
import zipfile

LINUX = "qr-login-linux.zip"
WINDOWS = "qr-login-windows-x64.zip"
SOURCE = "qr-login-source.zip"
EXE = "VpnPhoneSignIn.exe"

# Digests of the published files, checked against independent rebuilds.
# A user can check one download without trusting a checksum file next to it.
WINUI = "winui-v0.2.0-rc.1"
PUBLISHED = {
    LINUX: ("v0.1.0", "0b04cfbb85c14bd134c233a600c95c29733417961519e4634fd8babbf1b6f1f5"),
    SOURCE: ("v0.1.0", "4497a6ae5b9734233ddfa4b815120aee3373d3aa9a9a5a852da700aa23f59430"),
    WINDOWS: ("v0.1.0", "7f814cb375a35da4dfb1a4dee64c77c989f5763ae6d9529b264f0d87d21077b3"),
    EXE: ("v0.1.0", "fd130b085dfe6b12febe7cfdc90f481a20851262c9db72818a0faee505e744b1"),
    "qr-login-winui-x64.zip": (WINUI, "fad60f12a55b8e353438f09718d687e99a82db8a8d9b3b71454a6c44a3830654"),
    "qr-login-winui-source.zip": (WINUI, "6aeaf3a812957512abe969e62c891f06de7175d8f1ce9f80bd7f29a931e38296"),
    "ProtonVPN.Client.exe": (WINUI, "b809daa96b5e679b203d6d3c99e6ba1144b74efc4d4afca29a7aa6188ef575a8"),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(content):
    return hashlib.sha256(content).hexdigest()


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_download(path):
    """Verify the original filename and exact bytes without opening an archive."""
    require(path.name in PUBLISHED, "Unknown download. Use the original release filename.")
    release, expected = PUBLISHED[path.name]
    require(not path.is_symlink() and path.is_file(), f"Expected a regular file named {path.name}")
    require(file_digest(path) == expected, f"Checksum mismatch for {path.name}. Do not run it.")
    if path.name in (WINDOWS, EXE):
        print("Warning! Bkav flagged the v0.1.0 Windows Forms companion. Do not run a flagged copy.",
              file=sys.stderr)
    return release, expected


def check_release(folder):
    """Verify one full release using only names and hashes from this checkout."""
    require(not folder.is_symlink() and folder.is_dir(), "Expected a release folder without a symlink")
    archives = {}
    for name, (release, checksum) in PUBLISHED.items():
        if name.endswith(".zip"):
            archives.setdefault(release, {})[name] = checksum

    names = {path.name for path in folder.iterdir()}
    for release, entries in archives.items():
        if names != set(entries) | {"SHA256SUMS"}:
            continue
        # Never use an untrusted checksum file to choose which paths to read.
        expected = "".join(f"{entries[name]}  {name}\n" for name in sorted(entries)).encode("ascii")
        manifest = folder / "SHA256SUMS"
        require(not manifest.is_symlink() and manifest.is_file(), "Expected a regular SHA256SUMS file")
        with manifest.open("rb") as stream:
            require(stream.read(len(expected) + 1) == expected, f"SHA256SUMS differs from {release}")
        for name in sorted(entries):
            check_download(folder / name)
        return release
    raise ValueError("Use a folder containing one complete release (all ZIPs and SHA256SUMS only). "
                     "To check one file, pass its path instead.")


def verify(root):
    sums = (root / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    expected = {LINUX, WINDOWS, SOURCE}
    require(len(sums) == len(expected), "Wrong checksum count")
    for line in sums:
        checksum, name = line.split("  ", 1)
        require(name in expected, "Unexpected or repeated filename")
        expected.remove(name)
        path = root / name
        require(file_digest(path) == checksum, f"Checksum mismatch: {name}")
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
    parser.add_argument("--published", action="store_true",
                        help="Check a published ZIP, EXE or complete release folder against known hashes")
    parser.add_argument("path", nargs="?", type=Path,
                        help="Download for --published, or a Linux and companion build directory (default dist)")
    args = parser.parse_args()
    try:
        if args.published:
            if args.path is None:
                parser.error("--published requires a file or release folder")
            if args.path.is_dir():
                tag = check_release(args.path)
                print(f"All ZIPs and SHA256SUMS match {tag}.")
            else:
                tag, checksum = check_download(args.path)
                print(f"{checksum}  {args.path.name}  (matches {tag})")
        else:
            verify(args.path or Path("dist"))
    except OSError as error:
        parser.error(error.strerror or "Could not read the file")
    except (ValueError, zipfile.BadZipFile, KeyError) as error:
        parser.error(str(error))
