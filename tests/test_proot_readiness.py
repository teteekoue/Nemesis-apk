"""Rootfs checks must resolve guest links inside the guest, never against the phone."""
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import proot_runtime as runtime

class RootfsReadinessTests(unittest.TestCase):
    def test_guest_absolute_parent_symlink_and_shell(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'etc').mkdir(); (p/'usr/bin').mkdir(parents=True)
            (p/'usr/bin/dash').write_text('guest shell')
            os.symlink('/usr/bin',p/'bin'); os.symlink('dash',p/'usr/bin/sh')
            (p/'.nemesis-rootfs-ready').write_text('v1 1\n')
            self.assertTrue(runtime._is_ready(p,'v1'))
            self.assertFalse(runtime._is_ready(p,'other'))
            (p/'usr/bin/dash').unlink()
            self.assertFalse(runtime._is_ready(p,'v1'))
    def test_hardlink_emulation_is_limited_to_tested_x86(self):
        for abi in ('x86', 'x86_64', 'armeabi-v7a', 'arm64-v8a'):
            with patch.object(runtime, '_ANDROID_ABI', abi):
                args=runtime._launch(Path('/tmp/libs'), '/guest', '/', [], ['/bin/true'])
                self.assertEqual('--link2symlink' in args, abi in ('x86', 'x86_64'))

    def test_mark_preserves_version_with_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'etc').mkdir(); (p/'bin').mkdir()
            (p/'bin/sh').write_text('shell')
            (p/'.nemesis-rootfs-ready').write_text('13 (Trixie) 1\n')
            runtime._mark_toolchain_ready(p)
            self.assertTrue(runtime._is_ready(p,'13 (Trixie)'))
            self.assertTrue(runtime._toolchain_ready(p))

    def test_link_escape_is_never_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'etc').mkdir(); (p/'bin').mkdir()
            os.symlink('../../outside',p/'bin/sh')
            (p/'.nemesis-rootfs-ready').write_text('v1 1\n')
            self.assertFalse(runtime._is_ready(p,'v1'))
