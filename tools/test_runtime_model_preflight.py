import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_windows_assets as checker
from download_runtime_models import recover


class ModelPreflight(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'source'
        self.source.write_bytes(b'known model fixture')
        self.expected = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.target = self.root / 'runtime/test.bin'

    def test_recover_and_reuse(self):
        recover(self.target, self.source.as_uri(), self.expected)
        self.assertEqual(self.target.read_bytes(), self.source.read_bytes())
        with patch('urllib.request.urlopen', side_effect=AssertionError('network used')):
            self.assertEqual(recover(self.target, None, self.expected), 'OK')

    def test_failed_download_preserves_target(self):
        self.target.parent.mkdir()
        self.target.write_bytes(b'existing data')
        with self.assertRaises(ValueError):
            recover(self.target, self.source.as_uri(), '0' * 64)
        self.assertEqual(self.target.read_bytes(), b'existing data')
        self.assertEqual(list(self.target.parent.iterdir()), [self.target])

    def test_checker_rejects_missing_pointer_and_wrong_content(self):
        self.target.parent.mkdir()
        with patch.object(checker, 'ROOT', self.root), patch.object(checker, 'REQUIRED_FILES', ()), \
             patch.object(checker, 'MODELS', [('runtime/test.bin', None, self.expected)]):
            self.assertEqual(checker.main(), 1)
            for data in (b'version https://git-lfs.github.com/spec/v1\n', b'x' * self.source.stat().st_size):
                self.target.write_bytes(data)
                self.assertEqual(checker.main(), 1)
            self.target.write_bytes(self.source.read_bytes())
            self.assertEqual(checker.main(), 0)


if __name__ == '__main__':
    unittest.main()
