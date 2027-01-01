"""Validation tests; synthetic image headers test labeling only, not OS support."""
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from types import SimpleNamespace
import os
import tarfile
import tempfile
import unittest
import zipfile
import package as pkg


class ReleaseAudit(unittest.TestCase):
    def test_native_regression_matrix_is_not_linux_x64_only(self):
        common = {'native_card_identity.py', 'native_test_dirty_diagnostics.py', 'native_merge_preview.py', 'native_worktree_paths.py'}
        posix = {'first_run_tui.py', 'native_reviewer_contract.py'}
        for target in pkg.TARGETS:
            with self.subTest(target=target):
                gates = dict(pkg.native_regressions(target, Path('qa')))
                self.assertEqual(set(gates), common if target.startswith('windows-') else common | posix)
                self.assertEqual(gates['native_merge_preview.py'], ['--timeout-case'])
                if 'native_reviewer_contract.py' in gates:
                    self.assertEqual(gates['native_reviewer_contract.py'], ['--report', str(Path('qa/review-contract.json'))])
                self.assertTrue(all((Path(pkg.__file__).parents[2]/'tests'/script).is_file() for script in gates))

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.src, self.out = self.path / 'source', self.path / 'dist'
        self.version = 'candidate'
        for rel in pkg.PAYLOAD:
            f = self.src / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes((rel + '\n').encode())

    def make(self, target='linux-x86_64'):
        file = self.path / f'test-header-{target}'
        h = bytearray(128)
        if target.startswith('linux-'):
            h[:6] = b'\x7fELF\x02\x01'
            h[16:18] = (3).to_bytes(2, 'little')
            h[24:32] = (4096).to_bytes(8, 'little')
            h[18:20] = (183 if target.endswith('arm64') else 62).to_bytes(2,'little')
        elif target.startswith('macos-'):
            h[:4] = b'\xcf\xfa\xed\xfe'
            h[4:8] = (0x0100000c if target.endswith('arm64') else 0x01000007).to_bytes(4,'little')
            h[12:16] = (2).to_bytes(4,'little')
        else:
            h[:2] = b'MZ'
            h[60:64] = (80).to_bytes(4,'little')
            h[80:86] = b'PE\0\0\x64\x86'
            h[102:104] = (2).to_bytes(2, 'little')
            h[104:106] = b'\x0b\x02'
        file.write_bytes(h)
        args = SimpleNamespace(label=self.version,target=target,binary=file,out=self.out,source=self.src)
        with redirect_stdout(StringIO()):
            pkg.pack(args)
        args.archive = self.out / (pkg.name(self.version,target) + pkg.suffix(target))
        args.native = False
        return args

    def verify(self, args):
        with redirect_stdout(StringIO()):
            pkg.verify(args)

    def test_roundtrip_all_expected_headers(self):
        for t in pkg.TARGETS:
            with self.subTest(target=t):
                self.verify(self.make(t))

    def test_deterministic_same_input(self):
        digests = {}
        for target in pkg.TARGETS:
            args = self.make(target)
            digests[target] = pkg.checksum(args.archive)
            other = self.make(target)
            self.assertEqual(digests[target], pkg.checksum(other.archive))

    def test_bad_arch_rejected(self):
        args = self.make()
        with self.assertRaisesRegex(ValueError,'does not match'):
            pkg.machine(args.binary,'linux-arm64')
        bad = self.path/'empty'; bad.write_bytes(b'MZ')
        with self.assertRaisesRegex(ValueError,'truncated'):
            pkg.machine(bad,'windows-x86_64')

    def test_non_executable_images_rejected(self):
        for target, pos, replacement in [('linux-arm64', 16, b'\x01\x00'),
                                          ('linux-x86_64', 24, bytes(8)),
                                          ('windows-x86_64', 102, b'\x02\x20')]:
            with self.subTest(target=target, pos=pos):
                a = self.make(target)
                b = bytearray(a.binary.read_bytes()); b[pos:pos+len(replacement)] = replacement
                a.binary.write_bytes(b)
                with self.assertRaisesRegex(ValueError, 'does not match'): pkg.machine(a.binary, target)

    def test_tag_bound_to_exact_source_version(self):
        (self.src/'package.blood').write_text('Package {\n    version: "1.1.0"\n}\n', encoding='utf-8')
        self.assertEqual(pkg.version_from_source(self.src, 'v1.1.0'), '1.1.0')
        for bad in ['v1.2.0', 'v1.1.x', 'v1.1.0.0', 'candidate']:
            with self.subTest(tag=bad), self.assertRaisesRegex(ValueError, 'does not match'):
                pkg.version_from_source(self.src, bad)

        (self.src/'package.blood').write_text('Package {\n    version: "1.1.1-rc.2"\n}\n', encoding='utf-8')
        self.assertEqual(pkg.version_from_source(self.src, 'v1.1.1-rc.2'), '1.1.1-rc.2')
        # Candidate builds do not pretend to carry a release tag.
        self.assertEqual(pkg.version_from_source(self.src), '1.1.1-rc.2')

    def test_tampered_archive_checksum(self):
        args=self.make()
        with args.archive.open('ab') as f: f.write(b'changed')
        with self.assertRaisesRegex(ValueError,'SHA-256'):
            self.verify(args)

    def test_receipt_filename_bound(self):
        args=self.make()
        f=args.archive.with_name(args.archive.name+'.sha256')
        f.write_bytes(f.read_bytes().replace(b'linux-x86_64',b'macos-arm64'))
        with self.assertRaisesRegex(ValueError,'SHA-256'):
            self.verify(args)

    def test_dirty_docs_detected(self):
        args=self.make()
        (self.src/'README.md').write_bytes(b'other version')
        with self.assertRaisesRegex(ValueError,'wrong source'):
            self.verify(args)

    def test_missing_payload_rejected(self):
        (self.src/'docs/operations.md').unlink()
        with self.assertRaisesRegex(ValueError,'missing/empty'):
            self.make()

    def test_corrupt_members_rejected(self):
        for variant, expected in [('extra','unexpected'),('missing','missing files'),('mode','permissions'),('duplicate','duplicate')]:
            with self.subTest(variant=variant):
                a=self.make()
                with tarfile.open(a.archive) as src:
                    rows=[(m,src.extractfile(m).read()) for m in src.getmembers()]
                if variant=='mode':
                    rows[0][0].mode=0o777
                if variant=='extra':
                    m=tarfile.TarInfo(pkg.name(self.version,a.target)+'/unexpected')
                    m.size=1;m.mode=0o644
                    rows.append((m,b'x'))
                if variant=='missing':
                    rows=rows[1:]
                if variant=='duplicate':
                    rows.append(rows[0])
                with tarfile.open(a.archive,'w:gz') as dst:
                    for m,data in rows: dst.addfile(m,BytesIO(data))
                receipt=a.archive.with_name(a.archive.name+'.sha256')
                receipt.write_bytes(f'{pkg.checksum(a.archive)}  {a.archive.name}\n'.encode())
                with self.assertRaisesRegex(ValueError,expected): self.verify(a)

    def test_windows_zip_with_missing_file(self):
        a=self.make('windows-x86_64')
        with zipfile.ZipFile(a.archive) as z:
            rows=[(i,z.read(i)) for i in z.infolist() if i.filename.rsplit('/',1)[-1]!='LICENSE']
        with zipfile.ZipFile(a.archive,'w') as z:
            for i,b in rows:z.writestr(i,b)
        receipt=a.archive.with_name(a.archive.name+'.sha256')
        receipt.write_bytes(f'{pkg.checksum(a.archive)}  {a.archive.name}\n'.encode())
        with self.assertRaisesRegex(ValueError,'missing files'):
            self.verify(a)

    def test_windows_native_machine_not_emulated(self):
        for process, host, expected in [(0, 0x8664, 'windows-x86_64'), (0, 0xaa64, 'windows-arm64'),
                                        (0x8664, 0xaa64, None), (0x014c, 0x8664, None), (0, 0, None)]:
            with self.subTest(process=process, host=host):
                if expected:
                    self.assertEqual(pkg.windows_native_target(process, host), expected)
                else:
                    with self.assertRaisesRegex(ValueError, 'native'):
                        pkg.windows_native_target(process, host)

    def test_wrong_arch_native_must_not_run(self):
        t = next(t for t in ('linux-x86_64','linux-arm64') if t!=pkg.host_target())
        with self.assertRaisesRegex(ValueError,'cannot claim native'):
            pkg.native(self.path,t,'1.1.0')

    def test_glibc_requirement_not_float(self):
        self.assertEqual(pkg.glibc_ceiling('GLIBC_2.2.5 GLIBC_2.9 GLIBC_2.34'),(2,34))
        for text in ('GLIBC_2.9 GLIBC_2.35', 'GLIBC_2.34 GLIBC_ABI_DT_RELR',
                     'GLIBC_2.34 GLIBC_PRIVATE','no version tags'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError,'requirements'):
                pkg.glibc_ceiling(text)

    def test_checksums_exact_set(self):
        args=self.make()
        with self.assertRaisesRegex(ValueError,'incomplete/unexpected'): pkg.checksums(args)
        for target in pkg.TARGETS:
            self.make(target)
        with redirect_stdout(StringIO()):
            pkg.checksums(args)
        manifest=(args.out/'SHA256SUMS.txt').read_text().splitlines()
        self.assertEqual(len(manifest),len(pkg.TARGETS))
        for line in manifest:
            digest,filename=line.split('  ')
            self.assertEqual(pkg.checksum(self.out/filename),digest)
        (args.out/'stray').touch()
        with self.assertRaisesRegex(ValueError,'incomplete/unexpected'): pkg.checksums(args)


if __name__=='__main__':
    unittest.main(verbosity=2)
