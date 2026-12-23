# SPDX-License-Identifier: GPL-3.0-or-later
"""Check both complete distributions, including the executable inside the ZIP."""
import argparse
import hashlib
from pathlib import Path
import zipfile

from package import BINARY, EXE, SOURCE, sha


def verify(folder):
    expected = {SOURCE, BINARY, 'SHA256SUMS'}
    if {entry.name for entry in folder.iterdir()} != expected:
        raise ValueError(f'Unexpected file set in {folder}')
    sums = ''.join(f'{sha(folder/name)}  {name}\n' for name in sorted([BINARY, SOURCE]))
    if (folder/'SHA256SUMS').read_bytes() != sums.encode():
        raise ValueError(f'Checksum mismatch in {folder}')
    with zipfile.ZipFile(folder/BINARY) as binary:
        with binary.open(EXE) as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if (binary.read(EXE + '.sha256') != f'{digest}  {EXE}\n'.encode() or
                binary.read('Install.ps1').count(digest.encode()) != 1):
            raise ValueError('Executable checksum mismatch')
    with zipfile.ZipFile(folder/SOURCE) as src:
        for name in ['prepared/src/Client/ProtonVPN.Client/ProtonVPN.Client.csproj',
                     'winui/build.py', 'winui/locks.json', 'winui/packages.json']:
            src.getinfo(name)
        if src.testzip():
            raise ValueError('Damaged source archive')
    return sums + f'{digest}  {EXE}\n'


def compare(one, two):
    if one.samefile(two):
        raise ValueError('Expected two separate builds')
    result = verify(one)
    if verify(two) != result:
        raise ValueError('Builds differ')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('one', type=Path)
    parser.add_argument('two', type=Path)
    args = parser.parse_args()
    print(compare(args.one, args.two))
