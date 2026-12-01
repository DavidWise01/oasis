import os
import shutil
import tempfile
import unittest
from pathlib import Path
import audit_historical as m

class Audit419(unittest.TestCase):
    def setUp(self):
        self.report = {**m.HOLD, 'schema': 'AETHER-418/actual-regression-v1',
            'records': [{'phase': n, 'classification': 'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD',
                         'observed_python_files': []} for n in m.PHASES],
            'phase_count': 13, 'qualified_count': 0, 'all_passed': False}
    def mark_pass(self, index=12):
        self.report['records'][index] = {'phase': 405+index,
            'classification': m.PASS, 'exit_code': 0, 'combined_output_bytes': 12,
            'combined_output_sha256': 'a'*64, 'output_over_limit': False}
        self.report['qualified_count'] += 1
        self.report['all_passed'] = self.report['qualified_count'] == 13
    def test_missing_history_is_unknown(self):
        r=m.assess(self.report)
        self.assertEqual(r['reported_passes'], 0)
        self.assertFalse(r['physical_act_allowed'])
    def test_one_legitimate_pass(self):
        self.mark_pass()
        self.assertEqual(m.assess(self.report)['reported_passes'], 1)
    def test_all_reported_passes_recounted(self):
        for n in range(13): self.mark_pass(n)
        self.assertEqual(m.assess(self.report)['reported_passes'],13)
    def test_false_total_count(self):
        self.report['qualified_count']=13
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_false_all_passed(self):
        self.report['all_passed']=True
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_phase_duplicate(self):
        self.report['records'][1]['phase']=405
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_missing_phase(self):
        self.report['records'].pop()
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_false_pass_exit(self):
        self.mark_pass();self.report['records'][-1]['exit_code']=1
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_missing_pass_digest(self):
        self.mark_pass();self.report['records'][-1]['combined_output_sha256']='not-sha'
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_false_failure_with_zero_exit(self):
        self.mark_pass();self.report['records'][-1]['classification']='FROZEN_REGRESSION_FAILURE_HOLD'
        self.report['qualified_count']=0
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_output_limit_conflict(self):
        self.mark_pass();self.report['records'][-1]['output_over_limit']=True
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_authority_promotion(self):
        self.report['physical_act_allowed']=True
        self.assertEqual(m.assess(self.report)['classification'],'HISTORICAL_REPORT_QUARANTINE_HOLD')
    def test_replay_detects_fresh_source_absence(self):
        self.mark_pass()
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(m.assess(self.report, Path(d))['classification'],
                             'PHASE417_REPLAY_DIVERGENCE_HOLD')
    def test_replay_exact_real_phase417(self):
        source=Path(os.environ.get('AETHER417_SOURCE_DIR',
            str(Path(__file__).resolve().parents[1]/'417')))
        with tempfile.TemporaryDirectory() as t:
            target=Path(t)/'aether'/'417'
            target.mkdir(parents=True)
            for file in source.glob('*.py'):
                shutil.copyfile(file,target/file.name)
            real=m.historical.check_phase(t,417)
            self.assertEqual(real['classification'],m.PASS)
            self.report['records'][-1]=real
            self.report['qualified_count']=1
            r=m.assess(self.report,Path(t))
            self.assertEqual(r['classification'],'HISTORICAL_REPORT_AUDITED_HOLD')
            self.assertTrue(r['phase417_replay']['exact_output_match'])

if __name__=='__main__':unittest.main()
