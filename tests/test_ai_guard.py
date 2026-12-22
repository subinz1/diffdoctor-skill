import json
import os
import subprocess
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
import ai_guard


class TestAIGuard(unittest.TestCase):
    def test_missing_skill_does_not_pass(self):
        with patch('sys.stderr', new_callable=StringIO) as output, \
             self.assertRaises(SystemExit) as status:
            ai_guard.run_json_audit('Missing', '/missing-skill-xyz.py', [])
        self.assertEqual(status.exception.code, 2)
        self.assertIn('not installed', output.getvalue())

    def test_unverified_package_makes_unified_audit_fail(self):
        responses = [
            [], {'violations': []}, {'grade': 'A', 'findings': []}, {},
            {'hallucinated': 0, 'typosquats': 0, 'unverified': 1,
             'errors': [], 'passed': False},
        ]
        with patch('ai_guard.run_json_audit', side_effect=responses), \
             patch('sys.stdout', new_callable=StringIO) as output, \
             self.assertRaises(SystemExit) as status:
            ai_guard.run_unified_audit('.', json_mode=True)
        report = json.loads(output.getvalue())
        self.assertEqual(status.exception.code, 1)
        self.assertEqual(report['packguard']['status'], 'FAIL')
        self.assertEqual(report['packguard']['unverified'], 1)

    def test_critical_review_finding_makes_unified_audit_fail(self):
        responses = [
            [], {'violations': []},
            {'grade': 'D', 'findings': [{'severity': 'critical'}]}, {},
            {'hallucinated': 0, 'typosquats': 0, 'unverified': 0,
             'errors': [], 'passed': True},
        ]
        with patch('ai_guard.run_json_audit', side_effect=responses), \
             patch('sys.stdout', new_callable=StringIO) as output, \
             self.assertRaises(SystemExit) as status:
            ai_guard.run_unified_audit('.', json_mode=True)
        report = json.loads(output.getvalue())
        self.assertEqual(status.exception.code, 1)
        self.assertFalse(report['passed'])

    def test_old_packguard_output_cannot_be_treated_as_verified(self):
        responses = [[], {'violations': []}, {'grade': 'A', 'findings': []}, {},
                     {'hallucinated': 0, 'typosquats': 0, 'passed': True}]
        with patch('ai_guard.run_json_audit', side_effect=responses), \
             patch('sys.stderr', new_callable=StringIO) as output, \
             self.assertRaises(SystemExit) as status:
            ai_guard.run_unified_audit('.', json_mode=True)
        self.assertEqual(status.exception.code, 2)
        self.assertIn('update PackGuard', output.getvalue())

    def test_composite_hook_preserves_existing_hook(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            hooks = root / '.git' / 'hooks'
            hooks.mkdir(parents=True)
            scripts = root / 'skill scripts'
            scripts.mkdir()
            names = ('TOKENLOCK_PY', 'STATEGUARD_PY', 'DIFFDOCTOR_PY', 'CODESCOUT_PY', 'PACKGUARD_PY')
            paths = {}
            for name in names:
                script = scripts / f'{name}.py'
                script.write_text('raise SystemExit(0)\n')
                paths[name] = str(script)
            with patch.multiple(ai_guard, **paths):
                self.assertTrue(ai_guard.install_all_hooks(directory))
                hook = hooks / 'pre-commit'
                original = hook.read_text()
                self.assertEqual(subprocess.run([str(hook)], cwd=directory).returncode, 0)
                self.assertFalse(ai_guard.install_all_hooks(directory))
                self.assertEqual(hook.read_text(), original)


if __name__ == '__main__':
    unittest.main()
