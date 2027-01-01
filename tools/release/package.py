"""Package and verify Blood AI Room delivery files; not required to run the room.

Invoke from a source checkout. A Windows archive uses ZIP, Unix uses tar.gz.
Never execute the archive in `verify` unless --native was explicitly given.
"""
import argparse
import gzip
import hashlib
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

TARGETS = ('linux-x86_64', 'linux-arm64', 'windows-x86_64', 'macos-arm64', 'macos-x86_64')
PAYLOAD = (
    'LICENSE', 'README.md', 'SECURITY.md', 'ROADMAP.md', 'AGENTS.md', 'CONTRIBUTING.md',
    'docs/tui.png', 'docs/web-ui.png', 'docs/operations.md', 'docs/macos.md',
    'examples/README.md', 'examples/live_demo.sh', 'examples/live_demo.ps1',
    'examples/walkthrough_csv/run_walkthrough.ps1', 'examples/walkthrough_csv/run_walkthrough.sh',
    'examples/walkthrough_csv/walkthrough.py',
)
EXE = {'ai_room', 'ai_room.exe', 'examples/live_demo.sh', 'examples/walkthrough_csv/run_walkthrough.sh'}


def require(value, message):
    if not value:
        raise ValueError(message)


def label(value):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,120}', value), f'Invalid archive label: {value!r}')
    return value


def name(version, target):
    return f'ai_room-{label(version)}-{target}'


def suffix(target):
    return '.zip' if target.startswith('windows-') else '.tar.gz'


def exe_name(target):
    return 'ai_room.exe' if target.startswith('windows-') else 'ai_room'


def checksum(path):
    dg = hashlib.sha256()
    with path.open('rb') as file:
        for block in iter(lambda: file.read(1 << 20), b''):
            dg.update(block)
    return dg.hexdigest()


def version_from_source(root, release_tag=None):
    match = re.search(r'^\s*version:\s*"([0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?)"\s*$',
                      (root / 'package.blood').read_text(encoding='utf-8'), re.M)
    require(match, 'missing package version')
    version = match[1]
    if release_tag is not None:
        require(release_tag == 'v' + version, f'release tag {release_tag!r} does not match source v{version}')
    return version


def machine(exe, target):
    """Check the image format and architecture independently of the filename."""
    with exe.open('rb') as src:
        hdr = src.read(64)
        require(len(hdr) == 64, 'executable header is truncated')
        if target.startswith('linux-'):
            arch = 183 if target.endswith('arm64') else 62
            valid = (hdr[:6] == b'\x7fELF\x02\x01' and int.from_bytes(hdr[18:20], 'little') == arch
                     and int.from_bytes(hdr[16:18], 'little') in (2, 3) and any(hdr[24:32]))
        elif target.startswith('macos-'):
            arch = 0x0100000c if target.endswith('arm64') else 0x01000007
            valid = (hdr[:4] == b'\xcf\xfa\xed\xfe' and int.from_bytes(hdr[4:8], 'little') == arch
                     and int.from_bytes(hdr[12:16], 'little') == 2)
        else:
            src.seek(int.from_bytes(hdr[60:64], 'little'))
            pe = src.read(26)
            valid = (hdr[:2] == b'MZ' and pe[:6] == b'PE\0\0\x64\x86'
                     and pe[24:26] == b'\x0b\x02' and int.from_bytes(pe[22:24], 'little') & 0x2002 == 2)
    require(valid, f'executable format/architecture does not match target {target}')


def pack(args):
    root, binary, target = args.source, args.binary, args.target
    dirname = name(args.label, target)
    args.out.mkdir(parents=True, exist_ok=True)
    archive = args.out / (dirname + suffix(target))
    machine(binary, target)
    files = {exe_name(target): binary, **{p: root / p for p in PAYLOAD}}
    for rel, path in files.items():
        require(path.is_file() and not path.is_symlink() and path.stat().st_size, f'missing/empty input: {rel}')
    # Do not leave a deceptively valid-looking partial archive in the output folder.
    with tempfile.TemporaryDirectory(dir=args.out, prefix='stage-') as stage:
        dest = Path(stage) / archive.name
        if target.startswith('windows-'):
            with zipfile.ZipFile(dest, 'x', compression=zipfile.ZIP_DEFLATED) as ar:
                for rel, path in sorted(files.items()):
                    meta = zipfile.ZipInfo(dirname + '/' + rel)
                    meta.create_system = 3
                    meta.external_attr = (stat.S_IFREG | (0o755 if rel in EXE else 0o644)) << 16
                    meta.compress_type = zipfile.ZIP_DEFLATED
                    with path.open('rb') as src, ar.open(meta, 'w') as sink:
                        shutil.copyfileobj(src, sink)
        else:
            with dest.open('xb') as out, gzip.GzipFile(filename='', fileobj=out, mode='wb', mtime=0) as gz:
                with tarfile.open(mode='w', fileobj=gz, format=tarfile.PAX_FORMAT) as ar:
                    for rel, path in sorted(files.items()):
                        meta = tarfile.TarInfo(dirname + '/' + rel)
                        meta.size = path.stat().st_size
                        meta.mode = 0o755 if rel in EXE else 0o644
                        with path.open('rb') as src:
                            ar.addfile(meta, src)
        os.replace(dest, archive)
    receipt = f'{checksum(archive)}  {archive.name}\n'
    archive.with_name(archive.name + '.sha256').write_bytes(receipt.encode('ascii'))
    print(receipt, end='')


def unpack(archive, target, dirname, root, source):
    """Accept only the exact allowlist; never extract links or follow archive paths."""
    allowed = {f'{dirname}/{rel}': rel for rel in (exe_name(target), *PAYLOAD)}
    seen = set()
    def transfer(full, regular, mode, length, read):
        require(full in allowed and full not in seen and regular, f'unexpected, duplicate or non-file: {full}')
        require(0 < length <= 128 * (1 << 20), f'invalid file size: {full}')
        seen.add(full)
        rel = allowed[full]
        want = 0o755 if rel in EXE else 0o644
        require(mode & 0o7777 == want, f'incorrect file permissions: {full}')
        dst = root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        with read() as src, dst.open('xb') as file:
            shutil.copyfileobj(src, file)
        require(dst.stat().st_size == length, f'length mismatch: {full}')
        dst.chmod(want)
        if rel in PAYLOAD:
            require(checksum(dst) == checksum(source / rel), f'wrong source file: {rel}')
    if target.startswith('windows-'):
        with zipfile.ZipFile(archive) as ar:
            for item in ar.infolist():
                mode = item.external_attr >> 16
                transfer(item.filename, stat.S_ISREG(mode), mode, item.file_size, lambda: ar.open(item))
    else:
        with tarfile.open(archive, 'r:gz') as ar:
            for item in ar:
                transfer(item.name, item.isreg(), item.mode, item.size, lambda: ar.extractfile(item))
    require(set(allowed) == seen, 'missing files: ' + ', '.join(sorted(set(allowed) - seen)))
    machine(root / exe_name(target), target)


def windows_native_target(process_machine, native_machine):
    # Per IsWow64Process2, IMAGE_FILE_MACHINE_UNKNOWN in the *process* field
    # denotes a non-emulated process. A reported native machine is still required.
    architectures = {0x8664: 'x86_64', 0xaa64: 'arm64'}
    require(process_machine == 0 and native_machine in architectures,
            f'cannot claim native Windows execution: process=0x{process_machine:04x}, OS=0x{native_machine:04x}')
    return 'windows-' + architectures[native_machine]


def host_target():
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes
        try:
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            probe = kernel.IsWow64Process2
            probe.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.USHORT), ctypes.POINTER(wintypes.USHORT)]
            probe.restype = wintypes.BOOL
            process_machine, native_machine = wintypes.USHORT(), wintypes.USHORT()
            require(probe(kernel.GetCurrentProcess(), ctypes.byref(process_machine), ctypes.byref(native_machine)),
                    'cannot verify native Windows execution: IsWow64Process2 failed')
        except (AttributeError, OSError) as exc:
            raise ValueError('cannot verify native Windows execution: IsWow64Process2 unavailable') from exc
        return windows_native_target(process_machine.value, native_machine.value)
    sysname = {'linux': 'linux', 'win32': 'windows', 'darwin': 'macos'}.get(sys.platform, 'unknown')
    arch = {'amd64': 'x86_64', 'aarch64': 'arm64'}.get(platform.machine().lower(), platform.machine().lower())
    return sysname + '-' + arch


def glibc_ceiling(vinfo):
    versions = [tuple(int(n) for n in s.split('.'))
                for s in re.findall(r'\bGLIBC_(\d+(?:\.\d+)+)\b', vinfo)]
    require(versions and max(versions) <= (2, 34) and 'GLIBC_ABI_DT_RELR' not in vinfo and 'GLIBC_PRIVATE' not in vinfo,
            f'ELF GNU libc requirements exceed release floor (saw {sorted(set(versions))[-1:]})')
    return max(versions)


def native(root, target, version):
    require(host_target() == target, f'cannot claim native {target} on {host_target()}')
    exe = root / exe_name(target)
    work = root.parent
    env = {k: v for k, v in os.environ.items() if not k.startswith(('AI_ROOM_', 'GIT_'))}
    env.update(AI_ROOM_DATA_DIR=str(work / 'room data'), GIT_CONFIG_NOSYSTEM='1',
               GIT_CONFIG_GLOBAL=os.devnull, PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    def call(*args, timeout=90, cwd=work):
        return subprocess.run([str(s) for s in args], env=env, check=True, stdin=subprocess.DEVNULL,
                              cwd=cwd, timeout=timeout, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT).stdout.decode('utf-8', 'replace')
    if target.startswith('linux-'):
        vinfo = call('readelf', '--version-info', exe)
        print('packaged ELF GLIBC ceiling:', '.'.join(str(n) for n in glibc_ceiling(vinfo)))
    elif target.startswith('macos-'):
        translated = subprocess.run(['sysctl', '-in', 'sysctl.proc_translated'], capture_output=True, check=False)
        require(translated.stdout.strip() != b'1', 'Rosetta smoke is not native Intel acceptance')
        call('codesign', '--verify', '--strict', exe)
    output = call(exe, '--version').strip()
    require(re.search(r'(?<![.0-9A-Za-z-])' + re.escape(version) + r'(?![.0-9A-Za-z-])', output),
            f'packaged version mismatch: expected {version}, got {output!r}')
    call(exe, '--help')
    require('8765' in call(exe, '--mcp-config', '--port', '8765'), 'invalid standalone MCP config')
    blocked = subprocess.run([str(exe), '--call', 'http://example.com/mcp', 'room_status', '{}'],
                             cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=5)
    require(blocked.returncode == 2, 'non-loopback --call must be rejected')
    repo = work / 'test repo ü'
    call('git', 'init', '-q', '-b', 'main', repo)
    (repo / 'fixture.txt').write_text('package smoke\n', encoding='utf-8')
    call('git', '-C', repo, 'add', 'fixture.txt')
    call('git', '-C', repo, '-c', 'user.name=CI', '-c', 'user.email=qa@example.invalid',
         'commit', '-q', '--allow-empty', '-m', 'initial')
    call(exe, '--inspect', repo, 'fixture.txt')
    log = work / 'room.log'
    with log.open('wb') as logfile:
        proc = subprocess.Popen([str(exe), 'start', str(repo), '--port', '0'], cwd=root, env=env,
                                stdin=subprocess.DEVNULL, stdout=logfile, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 20
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            while time.monotonic() < deadline and proc.poll() is None:
                info = log.read_bytes().decode('utf-8', 'replace')
                port = re.search(r'Web UI: http://127\.0\.0\.1:([1-9]\d*)/', info)
                if port:
                    base = 'http://127.0.0.1:' + port[1]
                    try:
                        with opener.open(base + '/health', timeout=1) as r:
                            if r.status == 200:
                                break
                    except OSError:
                        pass
                time.sleep(0.06)
            else:
                raise ValueError(f'packaged start failed (exit={proc.poll()}): '+log.read_text(errors='replace')[-1200:])
            with opener.open(base + '/', timeout=5) as resp:
                require(resp.status == 200 and b'<html' in resp.read().lower(), 'room UI did not return HTML')
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    if sys.platform == 'win32':
        replay = call('powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-File',
                      root / 'examples/walkthrough_csv/run_walkthrough.ps1', exe, cwd=root)
    else:
        replay = call('sh', root / 'examples/walkthrough_csv/run_walkthrough.sh', exe, cwd=root)
    for signal in ['1/4 Before: red', '2/4 Independent scripted reviewer:', '3/4 PASS:', '4/4 Main unchanged']:
        require(signal in replay, 'CSV replay missing: ' + signal)
    print('native: packaged start, /health, Web UI, 4/4 CSV worktree/review/receipt; original untouched')


def native_regressions(target, report_dir):
    """Offline regressions to run against the binary just extracted on a native host."""
    require(target in TARGETS, 'unknown native target: ' + target)
    gates = [
        ('native_merge_preview.py', ['--timeout-case']),
        ('native_card_identity.py', []),
        ('native_worktree_paths.py', []),
        ('native_test_dirty_diagnostics.py', []),
    ]
    # The PTY script uses fcntl/termios, and the simulated vendor CLI is a
    # POSIX shebang executable. Neither is a Win32 executable/console test.
    if not target.startswith('windows-'):
        gates += [('first_run_tui.py', []),
                  ('native_reviewer_contract.py', ['--report', str(report_dir/'review-contract.json')])]
    return gates


def verify(args):
    dirname = name(args.label, args.target)
    require(args.archive.name == dirname + suffix(args.target), 'archive filename does not match label/target')
    verify_receipt(args.archive)
    # Always run outside the checkout, as an ordinary download user would.
    with tempfile.TemporaryDirectory(prefix='blood delivered ') as temp:
        root = Path(temp).resolve() / dirname
        unpack(args.archive, args.target, dirname, root, args.source.resolve())
        if args.native:
            if args.target.startswith('macos-'):
                subprocess.run(['bash', str(args.source.resolve()/'tools/macos/verify.sh'),
                                args.target.split('-', 1)[1], str(root/exe_name(args.target))], check=True, timeout=60)
            version = version_from_source(args.source, args.label if args.label.startswith('v') else None)
            native(root, args.target, version)
            # Verify room identity on this actual filesystem, not an OS-name heuristic:
            # case-sensitive repositories stay separate; case aliases reopen one room.
            subprocess.run([sys.executable, str(args.source.resolve() / 'tests/native_room_identity.py'),
                            str(root / exe_name(args.target))], check=True, timeout=120)
            # Refuse writes to another checkout's room on every native target.
            subprocess.run([sys.executable, str(args.source.resolve() / 'tests/native_room_ownership.py'),
                            str(root / exe_name(args.target))], check=True, timeout=120)
            tests = args.source.resolve() / 'tests'
            executable = str(root / exe_name(args.target))
            for script, options in native_regressions(args.target, root.parent):
                subprocess.run([sys.executable, '-X', 'utf8', '-B', str(tests/script), executable, *options],
                               env={**os.environ, 'PYTHONUTF8': '1'}, check=True, timeout=240)
            if args.target == 'windows-x86_64':
                print('Not run on Win32: POSIX PTY and POSIX shebang simulated-reviewer fixtures. '
                      'Portable integration, ID and dirty-test regressions were run.')
                # Exercise the installed app through the common PS 5.1 and PS 7 shells;
                # this test is in the source tree, not an end-user runtime dependency.
                for ps in ('powershell.exe', 'pwsh.exe'):
                    subprocess.run([sys.executable, str(args.source.resolve() / 'tests/windows_demo_utf8.py'),
                                    str(root / exe_name(args.target)), str(root), ps], check=True, timeout=120)
            if args.report:
                args.report.parent.mkdir(parents=True, exist_ok=True)
                subprocess.run([sys.executable, str(args.source.resolve()/'tools/release/acceptance.py'),
                                '--binary', str(root/exe_name(args.target)), '--archive', str(args.archive.resolve()),
                                '--expected-archive-sha', checksum(args.archive), '--report', str(args.report.resolve())],
                               check=True, timeout=240)
    print('archive members, source bytes, modes and binary architecture verified:', args.archive.name)


def verify_receipt(archive):
    expected = f'{checksum(archive)}  {archive.name}\n'.encode('ascii')
    require(archive.with_name(archive.name + '.sha256').read_bytes() == expected,
            f'archive SHA-256 receipt mismatch: {archive.name}')


def checksums(args):
    if getattr(args, 'release_source', None) is not None:
        version_from_source(args.release_source, args.label)
    ordered = sorted(name(args.label, t) + suffix(t) for t in TARGETS)
    actual = sorted(p.name for p in args.out.iterdir() if p.name != 'SHA256SUMS.txt')
    required = sorted(ordered + [n + '.sha256' for n in ordered])
    require(required == actual, f'incomplete/unexpected asset set; required: {required}; found: {actual}')
    for n in ordered:
        verify_receipt(args.out / n)
    data = ''.join(f'{checksum(args.out / n)}  {n}\n' for n in ordered)
    (args.out / 'SHA256SUMS.txt').write_bytes(data.encode('ascii'))
    print(data, end='')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='cmd', required=True)
    for cmd, fn in [('pack', pack), ('verify', verify), ('checksums', checksums)]:
        sub = commands.add_parser(cmd)
        sub.add_argument('--label', required=True)
        if cmd != 'checksums':
            sub.add_argument('--target', choices=TARGETS, required=True)
            sub.add_argument('--source', type=Path, default=Path.cwd())
        if cmd != 'verify':
            sub.add_argument('--out', type=Path, required=True)
        if cmd == 'checksums':
            sub.add_argument('--release-source', type=Path, help='require label to match v<package version> exactly before publishing')
        if cmd == 'pack':
            sub.add_argument('--binary', type=Path, required=True)
        if cmd == 'verify':
            sub.add_argument('--archive', type=Path, required=True)
            sub.add_argument('--native', action='store_true')
            sub.add_argument('--report', type=Path, help='also run the independent acceptance harness and keep its JSON evidence')
        sub.set_defaults(run=fn)
    args = parser.parse_args()
    if getattr(args, 'report', None) and not args.native:
        parser.error('--report requires --native')
    try:
        args.run(args)
    except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile, tarfile.TarError) as exc:
        raise SystemExit(f'{args.cmd}: {exc}')
