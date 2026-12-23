# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the patched Windows x64 WinUI application, without installing a VPN service."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from prepare import prepare
from package import BINARY, EXE, SOURCE, client_sources, package_binary, package_source, sha, verify_assets

APP = Path('src/Client/ProtonVPN.Client/ProtonVPN.Client.csproj')
LOCK = ROOT / 'winui/locks.json'


def write_json(path, obj):
    path.write_bytes((json.dumps(obj, sort_keys=True, separators=(',', ':')) + '\n').encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Unused build directory')
    parser.add_argument('--source-only', action='store_true', help='Create just the corresponding source ZIP')
    parser.add_argument('--upstream', type=Path)
    parser.add_argument('--refresh-locks', action='store_true', help='For maintainers only. Write proposed locks for review.')
    args = parser.parse_args()
    base = args.directory.resolve()
    src = base / 'client'
    target = base / 'app'
    report = base / 'report'
    base.mkdir(exist_ok=False, parents=True)
    report.mkdir()
    dist = base/'dist'
    dist.mkdir()
    if (ROOT/'prepared').is_dir():
        if args.upstream:
            raise ValueError('The source archive already contains patched sources')
        shutil.copytree(ROOT/'prepared', src)
    else:
        tree = base/'upstream'
        # Keep Git's Windows checkout defaults out of the source archive.
        os.environ.update(GIT_CONFIG_COUNT='2', GIT_CONFIG_KEY_0='core.autocrlf', GIT_CONFIG_VALUE_0='false',
                          GIT_CONFIG_KEY_1='core.eol', GIT_CONFIG_VALUE_1='lf')
        prepare('windows', tree, args.upstream.resolve() if args.upstream else None)
        subprocess.run(['git', 'apply', '--whitespace=error', ROOT/'winui/dependencies.patch',
                        ROOT/'winui/single-file.patch'], cwd=tree, check=True,
                       env={**os.environ, 'GIT_CEILING_DIRECTORIES': str(base)})
        # Compile from exactly the file set in the corresponding source distribution.
        for name, file in client_sources(tree).items():
            dest = src/name.removeprefix('prepared/')
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, dest)
    package_source(dist/SOURCE, src)
    if args.source_only:
        print(sha(dist/SOURCE), SOURCE)
        return
    sdk = json.loads((ROOT/'global.json').read_bytes())['sdk']['version']
    if subprocess.check_output(['dotnet', '--version'], cwd=src, text=True).strip() != sdk:
        raise RuntimeError("The installed SDK differs from global.json")
    if os.name != 'nt':
        raise RuntimeError('The XAML compiler requires a Windows x64 build host')
    cache = base / 'packages'
    env = dict(os.environ, NUGET_PACKAGES=str(cache), DOTNET_CLI_TELEMETRY_OPTOUT='1',
               DOTNET_NOLOGO='1', DOTNET_PROCESSOR_COUNT='2', DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE='true')
    if not args.refresh_locks:
        locks = json.loads(LOCK.read_bytes())
        for name, lock in locks.items():
            path = (src / name).resolve()
            if not path.is_relative_to(src) or path.name != 'packages.lock.json':
                raise ValueError(f'Invalid project lock path {name}')
            write_json(path, lock)

    flags = ['-p:Platform=x64', '-r', 'win-x64', '-m:1', '--nologo', '-p:SelfContained=true',
             '-p:Configuration=Release', '-p:Deterministic=true', '-p:ContinuousIntegrationBuild=true',
             '-p:EnableSourceControlManagerQueries=false', '-p:EnableSourceLink=false',
             '-p:IncludeSourceRevisionInInformationalVersion=false', '-p:DebugType=none',
             '-p:DebugSymbols=false', '-p:ConcurrentBuild=false', '-p:PublishAot=false',
             '-p:CsWinRTAotOptimizerEnabled=false', '-p:EmitCompilerGeneratedFiles=true', f'-p:PathMap={base}=/_/build']
    def run(*cmd):
        subprocess.run(['dotnet', *cmd, *flags], cwd=src, env=env, check=True)
    run('restore', APP, '--use-lock-file' if args.refresh_locks else '--locked-mode',
        '-p:WarningsAsErrors=NU1900%3BNU1901%3BNU1902%3BNU1903%3BNU1904', '--verbosity', 'quiet')
    actual = {f.relative_to(src).as_posix(): json.loads(f.read_bytes()) for f in src.rglob('packages.lock.json')}
    write_json(report/'locks.json', actual)
    if not args.refresh_locks and actual != locks:
        raise RuntimeError("Project dependency locks changed")
    packs = {f.relative_to(cache).as_posix(): sha(f) for f in cache.rglob('*.nupkg')}
    write_json(report/'packages.json', packs)
    if not args.refresh_locks and packs != json.loads((ROOT/'winui/packages.json').read_bytes()):
        raise RuntimeError("Restored package archives differ from recorded hashes")
    if args.refresh_locks:
        print('Proposed locks written. Review these and restore in locked mode before publishing.')
        return
    run('publish', APP, '--no-restore', '-o', str(target), '-clp:ErrorsOnly')
    pages = (src/APP.parent/'obj').rglob('SignInPageView.g.cs')
    if not any('QrConfirm' in path.read_text(encoding='utf-8-sig') for path in pages):
        raise RuntimeError("Missing compiled QR sign-in controls")
    if not (target/'ProtonVPN.Client.exe').is_file():
        raise RuntimeError('Missing WinUI executable')
    files = {f.relative_to(target).as_posix(): sha(f) for f in target.rglob('*') if f.is_file()}
    write_json(report/'files.json', files)
    for assembly in ('ProtonVPN.Client', 'ProtonVPN.Client.Core', 'ProtonVPN.Client.Common.UI'):
        project = next(src.rglob(assembly + '.csproj')).parent
        for generated in (project/'obj').rglob('*.cs'):
            dest = report/'generated'/assembly/generated.relative_to(project/'obj')
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(generated, dest)
        shutil.copyfile(src/'src/bin'/(assembly+'.dll'), report/(assembly+'.dll'))
    if set(files) != {EXE}:
        raise RuntimeError('Expected exactly one self-contained executable')
    verify_assets(target/EXE, src)
    package_binary(dist/BINARY, target/EXE, cache, packs)
    sums = ''.join(f'{sha(dist/name)}  {name}\n' for name in sorted([BINARY, SOURCE]))
    (dist/'SHA256SUMS').write_bytes(sums.encode())
    print(sums)
    print(f'Compiled WinUI client with {len(files)} files and {len(packs)} pinned NuGet archives.')


if __name__ == '__main__':
    main()
