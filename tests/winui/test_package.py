# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline tests of the WinUI comparison gate, using non-executable fixtures."""
import hashlib
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'winui'))
from compare import compare
from package import archive, BINARY, EXE, SOURCE, sha, verify_assets


class PackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.one = Path(tmp.name) / 'one'
        self.two = Path(tmp.name) / 'two'
        self.make(self.one)
        self.make(self.two, reverse=True)

    def make(self, folder, reverse=False, data=b'fixture', wrong_hash=False):
        folder.mkdir()
        digest = hashlib.sha256(b'other' if wrong_hash else data).hexdigest()
        entries = [(EXE, data), ('Install.ps1', digest.encode()),
                   (EXE + '.sha256', f'{digest}  {EXE}\n'.encode())]
        archive(folder/BINARY, dict(reversed(entries) if reverse else entries))
        archive(folder/SOURCE, {name: b'fixture' for name in [
            'prepared/src/Client/ProtonVPN.Client/ProtonVPN.Client.csproj',
            'winui/build.py', 'winui/locks.json', 'winui/packages.json']})
        sums = ''.join(f'{sha(folder/name)}  {name}\n' for name in sorted([BINARY, SOURCE]))
        (folder/'SHA256SUMS').write_bytes(sums.encode())

    def test_order_does_not_change_archive(self):
        self.assertIn(sha(self.one/BINARY), compare(self.one, self.two))
        self.assertEqual((self.one/BINARY).read_bytes(), (self.two/BINARY).read_bytes())

    def test_corruption(self):
        for name in (BINARY, SOURCE, 'SHA256SUMS'):
            with self.subTest(name=name):
                with (self.two/name).open('ab') as stream:
                    stream.write(b'changed')
                with self.assertRaises(ValueError):
                    compare(self.one, self.two)
                shutil.copyfile(self.one/name, self.two/name)

    def test_different_executable_even_if_both_checksum_files_are_valid(self):
        other = self.two.parent/'different'
        self.make(other, data=b'other')
        with self.assertRaisesRegex(ValueError, 'Builds differ'):
            compare(self.one, other)

    def test_mismatched_installer(self):
        other = self.two.parent/'wrong'
        self.make(other, wrong_hash=True)
        with self.assertRaisesRegex(ValueError, 'Executable checksum mismatch'):
            compare(self.one, other)

    def test_refuse_self_comparison(self):
        with self.assertRaises(ValueError):
            compare(self.one, self.one)

    def test_require_asset_paths_in_extraction_manifest(self):
        assets = self.one/'src/Client/Common/ProtonVPN.Client.Common.UI/Assets'
        (assets/'Map/Data').mkdir(parents=True)
        (assets/'Map/Data/Map.geojson').write_bytes(b'{}')
        # Version 6 single-file bundle with two entries. A matching string in
        # the file payload does not make the map available to the loader.
        marker = bytes.fromhex('8b1202b96a612038727b930214d7a03213f5b9e6efae3318ee3b2dce24b36aae')
        correct = b'ProtonVPN.Client.Common.UI/Assets/Map/Data/Map.geojson'
        payload = correct + struct.pack('<Q', len(correct) + 40) + marker
        header = struct.pack('<III', 6, 0, 2) + b'\x02id' + bytes(40)
        def entry(path):
            return struct.pack('<QQQBB', 0, 2, 0, 0, len(path)) + path
        exe = self.one/EXE
        prefix = payload + header + entry(b'Assets/ProtonVPN.ico')
        exe.write_bytes(prefix + entry(b'Assets/Map/Data/Map.geojson'))
        with self.assertRaisesRegex(ValueError, 'Map.geojson'):
            verify_assets(exe, self.one)
        exe.write_bytes(prefix + entry(correct))
        verify_assets(exe, self.one)

    def test_refuse_ambiguous_names(self):
        for i, name in enumerate(['../parent', '/root', 'C:/root', 'a\\b', 'FILE']):
            with self.subTest(name=name), self.assertRaises(ValueError):
                archive(self.one/str(i), {name: b'a', 'file': b'b'})


if __name__ == '__main__':
    unittest.main()
