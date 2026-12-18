import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from dategate import audit, inspect_date

class DateGateTests(unittest.TestCase):
    def test_iso(self):
        self.assertEqual(inspect_date('2024-02-29','DMY')['normalized'],'2024-02-29')
        self.assertEqual(inspect_date('2025-02-29')['status'],'invalid')

    def test_same_spelling_two_sources(self):
        a = inspect_date('03/04/2026','MDY')
        b = inspect_date('03/04/2026','DMY')
        self.assertEqual((a['normalized'],b['normalized']),('2026-03-04','2026-04-03'))

    def test_unknown_and_ambiguous(self):
        r = inspect_date('03/04/2026')
        self.assertEqual((r['rule_id'],r['normalized'],r['candidates']),
                         ('DG-03',None,['2026-03-04','2026-04-03']))

    def test_single_candidate_does_not_release(self):
        self.assertEqual(inspect_date('21/08/2026')['status'],'needs_contract')
        self.assertEqual(inspect_date('03/03/2026')['status'],'needs_contract')

    def test_source_drift(self):
        self.assertEqual(inspect_date('21/08/2026','MDY')['status'],'profile_conflict')

    def test_roc(self):
        self.assertEqual(inspect_date('113/02/29','ROC_YMD')['normalized'],'2024-02-29')
        self.assertEqual(inspect_date('112/02/29','ROC_YMD')['status'],'invalid')

    def test_ymd_dots(self):
        self.assertEqual(inspect_date('2026.4.3','YMD')['normalized'],'2026-04-03')

    def test_date_boundaries(self):
        for value in ('', ' ', 'not a date', '04/05/26', '2026-13-23', '22-12/2026'):
            self.assertIsNone(inspect_date(value)['normalized'])

    def test_bad_csv(self):
        for value in ('source,date\na,b', 'id,source,date,date\na,b,c,d',
                      'id,source,date\na,b,c,d', 'id,source,date\na,b',
                      'id,source,date\na,b,c\na,b,d'):
            with self.assertRaises(ValueError):
                audit(io.StringIO(value), {})

    def test_cli_full_demo_and_ci_gate(self):
        cmd = [sys.executable,'dategate.py','examples/merged.csv',
               '--contracts','examples/contracts.json']
        run = subprocess.run(cmd + ['--require-clean'], capture_output=True, text=True)
        self.assertEqual(run.returncode,2,run.stderr)
        output = json.loads(run.stdout)
        self.assertEqual((output['total'],output['released'],output['held']),(9,4,5))
        self.assertEqual(json.loads(Path('examples/expected.json').read_text()), output)
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode,0)

if __name__ == '__main__':
    unittest.main()
