import pathlib
import tempfile
import unittest
from unittest.mock import patch
import historical_regression as h

class Historical418(unittest.TestCase):
    def test_manifest_405_417(self):
        self.assertEqual(len(h.PINS),13)
        self.assertEqual((min(h.PINS), max(h.PINS)),(405,417))
    def test_every_phase_two_pins(self):
        self.assertTrue(all(len(v)==2 and all(len(x)==40 for x in v) for v in h.PINS.values()))
    def test_blob_identity(self):
        self.assertEqual(h.git_blob(b''),'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391')
    def test_missing_sources_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(h.check_phase(pathlib.Path(tmp),405)['classification'],'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD')
    def test_modified_sources_not_executed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'aether'/'405';p.mkdir(parents=True)
            (p/'app.py').write_text('pass\n');(p/'test_app.py').write_text('pass\n')
            self.assertEqual(h.check_phase(tmp,405)['classification'],'FROZEN_SOURCE_MISMATCH_HOLD')
    def test_mismatch_skips_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(h.subprocess,'run',side_effect=AssertionError('should not run')):
                self.assertEqual(h.check_phase(tmp,417)['classification'],'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD')
    def test_full_summary_without_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=h.run_all(pathlib.Path(tmp))
            self.assertEqual(result['qualified_count'],0)
            self.assertEqual(result['phase_count'],13)
            self.assertFalse(result['all_passed'])
            self.assertFalse(result['physical_act_allowed'])
    def test_file_tamper_refused(self):
        self.assertNotEqual(h.git_blob(b'foo'),h.git_blob(b'foo!'))
    def test_manifest_determinism(self):
        self.assertEqual(sorted(h.PINS),list(range(405,418)))

if __name__=='__main__':unittest.main()
