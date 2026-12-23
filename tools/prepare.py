#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Materialize upstream source plus our changes. Never read an upstream working tree."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = {
    "linux": ("proton-vpn-gtk-app", "cddc5d9af3a1a87d339175ca08bd1f9c2ea751f1"),
    "windows": ("win-app", "52b9967ae9b196117adce7a52774dc148672b72c"),
}


def prepare(system, dest, upstream=None):
    slug, revision = UPSTREAM[system]
    if dest.exists():
        raise FileExistsError(f"Choose an unused directory for {dest}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        tmp = Path(tmp)
        if not upstream:
            upstream = tmp / "git"
            subprocess.run(["git", "init", "-q", upstream], check=True)
            subprocess.run(["git", "-C", upstream, "fetch", "--depth=1", "--no-tags",
                            f"https://github.com/ProtonVPN/{slug}.git", revision], check=True)
        archive = tmp / "base.tar"
        subprocess.run(["git", "-C", upstream, "archive", "-o", archive, revision], check=True)
        tree = tmp / "src"
        tree.mkdir()
        with tarfile.open(archive) as base:
            base.extractall(tree, filter="data")
        layer = ROOT / system
        subprocess.run(["git", "apply", "--whitespace=error", layer / "integration.patch"],
                       cwd=tree, check=True,
                       env={**os.environ, "GIT_CEILING_DIRECTORIES": str(tree.parent)})
        for subdir in ("proton", "tests") if system == "linux" else ("src",):
            for src in sorted((layer / subdir).rglob("*")):
                if not src.is_file() or src.suffix not in (".cs", ".csproj", ".py", ".json"):
                    continue
                if any(part in ("obj", "bin", "__pycache__") for part in src.relative_to(layer).parts):
                    continue
                target = tree / src.relative_to(layer)
                if target.exists() or src.is_symlink():
                    raise ValueError(f"Unexpected overlay path {src}")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, target)
        shutil.copyfile(ROOT / "global.json", tree / "global.json")
        os.rename(tree, dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("system", choices=UPSTREAM)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--upstream", type=Path, help="Local Git repository containing the pinned commit")
    args = parser.parse_args()
    prepare(args.system, args.dest.resolve(), args.upstream)
