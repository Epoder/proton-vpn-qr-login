# SPDX-License-Identifier: GPL-3.0-or-later
"""Package only reviewed inputs, the client executable and its installation script."""
import hashlib
import json
from pathlib import Path
import stat
import struct
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXE = 'ProtonVPN.Client.exe'
SOURCE = 'qr-login-winui-source.zip'
BINARY = 'qr-login-winui-x64.zip'
COMMON = ['LICENSE', 'NOTICE.md', 'docs/winui.md']
INPUTS = ['global.json', 'tools/prepare.py', 'winui/build.py', 'winui/package.py',
          'winui/Install.ps1', 'winui/compare.py', 'winui/locks.json', 'winui/packages.json',
          'winui/dependencies.patch', 'winui/single-file.patch', 'windows/integration.patch']


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_assets(exe, src):
    """Check the extraction paths in the pinned SDK's v6 single-file manifest."""
    assets = src/'src/Client/Common/ProtonVPN.Client.Common.UI/Assets'
    if not (assets/'Map/Data/Map.geojson').is_file():
        raise ValueError('Missing source map')
    expected = {'Assets/ProtonVPN.ico'}
    expected.update(p.relative_to(assets.parent.parent).as_posix() for p in assets.rglob('*')
                    if p.suffix.lower() in {'.geojson', '.ico', '.png', '.svg', '.ttf'})
    marker = bytes.fromhex('8b1202b96a612038727b930214d7a03213f5b9e6efae3318ee3b2dce24b36aae')
    with exe.open('rb') as stream:
        def string():
            # .NET BinaryWriter prefixes each UTF-8 string with a 7-bit encoded length.
            size = 0
            for shift in range(0, 35, 7):
                byte, = stream.read(1)
                size |= (byte & 127) << shift
                if byte < 128 and size <= 65535:
                    return stream.read(size).decode('utf-8')
            raise ValueError('Invalid bundle string length')

        data = stream.read(16 * 1024 * 1024)
        position = data.index(marker)
        offset, = struct.unpack_from('<Q', data, position - 8)
        stream.seek(offset)
        major, minor, count = struct.unpack('<III', stream.read(12))
        if (major, minor) != (6, 0):
            raise ValueError('Unexpected .NET bundle format')
        string()  # bundle ID
        stream.seek(40, 1)  # deps.json and runtimeconfig.json locations, flags
        for _ in range(count):
            stream.seek(25, 1)  # offset, original/compressed sizes, file type
            expected.discard(string())
    if expected:
        raise ValueError(f'Missing {len(expected)} bundled assets including {min(expected)}')


def archive(path, files):
    """Fixed order, timestamp and permissions. Stored data avoids zlib variation."""
    seen = set()
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_STORED) as out:
        for name, value in sorted(files.items()):
            if (not name or name.casefold() in seen or '\\' in name or ':' in name or
                    set(name.split('/')) & {'', '.', '..'}):
                raise ValueError(f'Unsafe archive name {name}')
            seen.add(name.casefold())
            entry = zipfile.ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            out.writestr(entry, value.read_bytes() if isinstance(value, Path) else value)


def client_sources(tree):
    """Collect just the 143 project directories used by this build, before restore."""
    paths = {Path(p) for p in ['Directory.Build.props', 'Directory.Packages.props',
                               'src/GlobalAssemblyInfo.cs', 'src/AppInstanceConstants.cs',
                               'LICENSE', 'nuget.config', 'global.json']}
    for lock in json.loads((ROOT/'winui/locks.json').read_bytes()):
        project = Path(lock).parent
        if project.parts[0] != 'src' or '..' in project.parts:
            raise ValueError(lock)
        for f in (tree/project).rglob('*'):
            rel = f.relative_to(tree)
            if f.is_symlink() or set(rel.parts) & {'obj', 'bin', '.git', '__pycache__'}:
                raise ValueError(f'Unclean source tree at {rel}')
            if f.is_file() and f.name != 'packages.lock.json':
                if f.suffix.lower() in {'.dll', '.exe', '.pdb', '.sys', '.user', '.pfx', '.key'}:
                    raise ValueError(f'Unexpected file {rel}')
                paths.add(rel)
    return {f'prepared/{path.as_posix()}': tree/path for path in sorted(paths)}


def common():
    files = {path: ROOT/path for path in COMMON}
    for path in sorted((ROOT/'LICENSES').glob('*.txt')):
        files['LICENSES/' + path.name] = path
    return files


def package_source(path, tree):
    files = common() | client_sources(tree)
    files.update({p: ROOT/p for p in INPUTS})
    archive(path, files)


def notices(cache, packages):
    """Read the exact package bytes, preserving license files and authorship metadata."""
    files = {}
    index = ['WinUI build and runtime dependencies', 'Matching source archive ' + SOURCE,
             'Some packages below are build tools only. Each retains its own terms.',
             'The Noto Sans Tagalog font is distributed under the SIL OFL in LICENSES.', '']
    for name, digest in sorted(packages.items()):
        path = cache/name
        if sha(path) != digest:
            raise ValueError(f'Changed NuGet package {name}')
        with zipfile.ZipFile(path) as package:
            spec, = [f for f in package.namelist() if f.endswith('.nuspec') and '/' not in f]
            meta = ET.fromstring(package.read(spec)).find('{*}metadata')
            def field(key):
                return (meta.findtext('{*}' + key) or '').strip()
            package_id = field('id') + '/' + field('version')
            license_id = field('license').replace('\\', '/')
            index += [package_id, field('authors'), field('copyright'), license_id,
                      field('licenseUrl'), 'https://www.nuget.org/packages/' + package_id, '']
            prefix = 'LICENSES/NuGet/' + package_id + '/'
            for entry in package.namelist():
                leaf = entry.rsplit('/', 1)[-1].lower()
                if not leaf or not (entry == license_id or leaf.startswith(
                        ('license', 'licence', 'third-party', 'thirdparty', 'notice',
                         'copyright', 'sdk_license', 'dotnet_library_license'))):
                    continue
                files[prefix + entry] = package.read(entry)
            if license_id in ('MIT', 'BSD-2-Clause', 'BSD-3-Clause'):
                template = (ROOT/'LICENSES'/(license_id + '.txt')).read_text(encoding='utf-8')
                owner = field('copyright') or 'Copyright ' + field('authors')
                lines = [owner if '<year>' in line else line for line in template.splitlines()]
                files[prefix + license_id + '.txt'] = ('\n'.join(lines) + '\n').encode()
    files['LICENSES/Dependencies.txt'] = '\n'.join(index).encode()
    return files


def package_binary(path, exe, cache, packages):
    if packages != json.loads((ROOT/'winui/packages.json').read_bytes()):
        raise ValueError('Package list differs from pinned inputs')
    digest = sha(exe)
    script = (ROOT/'winui/Install.ps1').read_bytes()
    if script.count(b'@CLIENT_SHA256@') != 1:
        raise ValueError('Expected one installer checksum placeholder')
    files = common() | notices(cache, packages)
    files[EXE] = exe
    files[EXE + '.sha256'] = f'{digest}  {EXE}\n'.encode()
    files['Install.ps1'] = script.replace(b'@CLIENT_SHA256@', digest.encode())
    archive(path, files)
