# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the patched Windows x64 WinUI application, without installing a VPN service."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from prepare import prepare

APP = Path('src/Client/ProtonVPN.Client/ProtonVPN.Client.csproj')
LOCK = ROOT / 'winui/locks.json'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, obj):
    path.write_bytes((json.dumps(obj, sort_keys=True, separators=(',', ':')) + '\n').encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='Unused build directory')
    parser.add_argument('--upstream', type=Path)
    parser.add_argument('--refresh-locks', action='store_true', help='For maintainers only. Write proposed locks for review.')
    args = parser.parse_args()
    base = args.directory.resolve()
    src = base / 'client'
    target = base / 'app'
    report = base / 'report'
    base.mkdir(exist_ok=False, parents=True)
    report.mkdir()
    prepare("windows", src, args.upstream.resolve() if args.upstream else None)
    subprocess.run(['git', 'apply', '--whitespace=error', ROOT/'winui/dependencies.patch'],
                   cwd=src, env={**os.environ, 'GIT_CEILING_DIRECTORIES': str(base)}, check=True)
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
             '-p:DebugSymbols=false', '-p:ConcurrentBuild=false', '-p:EmitCompilerGeneratedFiles=true', f'-p:PathMap={base}=/_/build']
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
    run('publish', APP, '--no-restore', '-o', str(target), '-clp:ErrorsOnly')
    pages = (src/APP.parent/'obj').rglob('SignInPageView.g.cs')
    if not any('QrConfirm' in path.read_text(encoding='utf-8-sig') for path in pages):
        raise RuntimeError("Missing compiled QR sign-in controls")
    for filename in ['ProtonVPN.Client.exe','ProtonVPN.Client.dll','ProtonVPN.Client.deps.json','coreclr.dll']:
        if not (target/filename).is_file():
            raise RuntimeError(f'Missing {filename}')
    files = {f.relative_to(target).as_posix(): sha(f) for f in target.rglob('*') if f.is_file()}
    write_json(report/'files.json', files)
    for assembly in ('ProtonVPN.Client', 'ProtonVPN.Client.Core', 'ProtonVPN.Client.Common.UI'):
        project = next(src.rglob(assembly + '.csproj')).parent
        for generated in (project/'obj').rglob('*.cs'):
            dest = report/'generated'/assembly/generated.relative_to(project/'obj')
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(generated, dest)
        shutil.copyfile(target/(assembly+'.dll'), report/(assembly+'.dll'))
    print(f'Compiled WinUI client with {len(files)} files and {len(packs)} pinned NuGet archives.')


if __name__ == '__main__':
    main()
