import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import isolated_phase as m

class Isolated420(unittest.TestCase):
    def test_exact_frozen_set(self):
        self.assertEqual(sorted(m.frozen.PINS), list(range(405, 418)))
    def test_outside_range_refused(self):
        with self.assertRaisesRegex(ValueError, 'PHASE_OUTSIDE_FROZEN_SET'):
            m.qualify(Path('/tmp'), 404)
    def test_bool_refused_as_phase(self):
        with self.assertRaisesRegex(ValueError, 'PHASE_OUTSIDE_FROZEN_SET'):
            m.qualify(Path('/tmp'), True)
    def test_missing_source_is_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            item = m.qualify(d, 405)
        self.assertFalse(item['qualified'])
        self.assertEqual(item['classification'], 'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD')
    def test_each_phase_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            result = m.qualify(d, 406)
        self.assertEqual(result['source_phase'], 406)
        self.assertEqual(result['historical_record']['phase'], 406)
        self.assertEqual(len(result['pinned_git_blobs']), 2)
    def test_local_frozen_417_executes(self):
        checkout = Path(os.environ.get('AETHER420_CHECKOUT', str(Path(__file__).resolve().parents[1] / 'aether419' / 'local-checkout'))).resolve()
        result = m.qualify(checkout, 417)
        self.assertEqual(result['classification'], 'FROZEN_REGRESSION_PASS_HOLD')
        self.assertTrue(result['qualified'])
        self.assertEqual(result['historical_record']['exit_code'], 0)
    def test_local_417_source_pin(self):
        checkout = Path(os.environ.get('AETHER420_CHECKOUT', str(Path(__file__).resolve().parents[1] / 'aether419' / 'local-checkout'))).resolve()
        source = checkout / 'aether' / '417'
        blobs = [m.frozen.git_blob(path.read_bytes()) for path in source.glob('*.py')]
        self.assertEqual(set(blobs), set(m.frozen.PINS[417]))
    def test_frozen_runner_cannot_be_reclassified(self):
        with patch.object(m.frozen, 'check_phase', return_value={'phase': 405, 'classification': 'PASS'}):
            with self.assertRaisesRegex(ValueError, 'UNRECOGNIZED_HISTORICAL_RECORD'):
                m.qualify('.', 405)
    def test_other_phase_response_refused(self):
        with patch.object(m.frozen, 'check_phase', return_value={
                'phase': 406, 'classification': 'FROZEN_REGRESSION_PASS_HOLD'}):
            with self.assertRaisesRegex(ValueError, 'UNRECOGNIZED_HISTORICAL_RECORD'):
                m.qualify('.', 405)
    def test_write_once(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'receipt.json'
            self.assertEqual(len(m.write_once(path, m.qualify(d, 405))), 64)
            with self.assertRaises(FileExistsError):
                m.write_once(path, m.qualify(d, 405))
    def test_no_custody_promotion(self):
        with tempfile.TemporaryDirectory() as d:
            result = m.qualify(d, 405)
        self.assertFalse(result['independent_custody_verified'])
        self.assertFalse(result['historical_finality_verified'])
        self.assertFalse(result['physical_act_allowed'])

if __name__ == '__main__':
    unittest.main()
