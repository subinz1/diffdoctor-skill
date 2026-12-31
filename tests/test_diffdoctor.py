import unittest
import os
import sys

# Add scripts directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
from diffdoctor import analyze_diff, calculate_grade

class TestDiffDoctor(unittest.TestCase):
    def setUp(self):
        self.fixtures_dir = os.path.join(os.path.dirname(__file__), '..', 'fixtures')
        self.trapped_patch = os.path.join(self.fixtures_dir, 'trapped_diff.patch')
        self.healthy_patch = os.path.join(self.fixtures_dir, 'healthy_diff.patch')

    def test_analyzes_trapped_diff_detects_all_hazards(self):
        with open(self.trapped_patch, 'r') as f:
            diff_text = f.read()

        findings = analyze_diff(diff_text)
        self.assertTrue(len(findings) >= 4, f"Expected at least 4 findings, got {len(findings)}")

        # Verify Test Theater caught (it.skip, @ts-ignore, toBeTruthy)
        theater_findings = [f for f in findings if f['trap'] == 'Test Theater']
        self.assertTrue(len(theater_findings) >= 2)

        # Verify Swallowed Exception caught
        swallowed = [f for f in findings if f['trap'] == 'Swallowed Exception']
        self.assertTrue(len(swallowed) >= 1)

        # Verify Debug Debris caught (console.log)
        debris = [f for f in findings if f['trap'] == 'Debug Debris']
        self.assertTrue(len(debris) >= 1)

        # Verify safety grade is F
        grade = calculate_grade(findings)
        self.assertEqual(grade, 'F')

    def test_analyzes_healthy_diff_gives_grade_A(self):
        with open(self.healthy_patch, 'r') as f:
            diff_text = f.read()

        findings = analyze_diff(diff_text)
        self.assertEqual(len(findings), 0, f"Expected 0 findings for clean diff, got {len(findings)}")

        grade = calculate_grade(findings)
        self.assertEqual(grade, 'A')

    def test_grade_calculation_thresholds(self):
        # 0 critical, 0 warning = A
        self.assertEqual(calculate_grade([]), 'A')

        # 0 critical, 1 warning = B
        self.assertEqual(calculate_grade([{'severity': 'warning'}]), 'B')

        # 0 critical, 3 warnings = C
        self.assertEqual(calculate_grade([{'severity': 'warning'}] * 3), 'C')

        # 1 critical = D
        self.assertEqual(calculate_grade([{'severity': 'critical'}]), 'D')

        # 2 critical = F
        self.assertEqual(calculate_grade([{'severity': 'critical'}, {'severity': 'critical'}]), 'F')

    def test_detects_secret_leak(self):
        # Concatenate prefix to avoid false-triggering git push protection during commit
        dummy_secret = 'sk' + '_live_' + '999999999999999999999999'
        fake_secret_diff = f"""diff --git a/src/config.ts b/src/config.ts
--- a/src/config.ts
+++ b/src/config.ts
@@ -1,3 +1,4 @@
+const stripeKey = "{dummy_secret}";
"""
        findings = analyze_diff(fake_secret_diff)
        secret_findings = [f for f in findings if f['trap'] == 'Secret Leak']
        self.assertEqual(len(secret_findings), 1)
        self.assertEqual(secret_findings[0]['severity'], 'critical')

    def test_markdown_formatter_generates_table(self):
        from diffdoctor import format_markdown_report
        findings = [{'severity': 'critical', 'trap': 'Secret Leak', 'file': 'src/config.ts', 'line': 1, 'message': 'Hardcoded Stripe live key'}]
        report = format_markdown_report('F', findings)
        self.assertIn("DiffDoctor AI Code Review Audit", report)
        self.assertIn("| `CRITICAL` | Secret Leak |", report)

    def test_hook_installation_preserves_existing_hook(self):
        import tempfile
        from pathlib import Path
        from diffdoctor import install_git_hook
        with tempfile.TemporaryDirectory() as directory:
            hooks = Path(directory) / '.git' / 'hooks'
            hooks.mkdir(parents=True)
            self.assertTrue(install_git_hook(directory))
            hook = hooks / 'pre-commit'
            original = hook.read_text()
            self.assertIn(os.path.abspath(__import__('diffdoctor').__file__), original)
            self.assertIn('--staged', original)
            self.assertFalse(install_git_hook(directory))
            self.assertEqual(hook.read_text(), original)

    def test_staged_audit_sees_changes_hidden_by_worktree_edits(self):
        import json
        import subprocess
        import tempfile
        from pathlib import Path
        script = os.path.abspath(__import__('diffdoctor').__file__)
        with tempfile.TemporaryDirectory() as directory:
            def git(*args):
                subprocess.run(['git', *args], cwd=directory, check=True, capture_output=True)

            git('init')
            git('config', 'user.name', 'Test User')
            git('config', 'user.email', 'test@example.com')
            source = Path(directory) / 'app.js'
            source.write_text('safe();\n')
            git('add', 'app.js')
            git('commit', '-m', 'base')
            source.write_text('debugger;\n')
            git('add', 'app.js')
            source.write_text('safe();\n')
            result = subprocess.run([sys.executable, script, '--staged', '--json'], cwd=directory,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertTrue(any(f['trap'] == 'Debug Debris'
                                for f in json.loads(result.stdout)['findings']))

    def test_base_comparison_does_not_include_uncommitted_changes(self):
        import json
        import subprocess
        import tempfile
        from pathlib import Path
        script = os.path.abspath(__import__('diffdoctor').__file__)
        with tempfile.TemporaryDirectory() as directory:
            def git(*args):
                subprocess.run(['git', *args], cwd=directory, check=True, capture_output=True)

            git('init')
            git('config', 'user.name', 'Test User')
            git('config', 'user.email', 'test@example.com')
            source = Path(directory) / 'app.js'
            source.write_text('safe();\n')
            git('add', 'app.js')
            git('commit', '-m', 'base')
            source.write_text('debugger;\n')
            result = subprocess.run([sys.executable, script, '--base', 'HEAD', '--json'],
                                    cwd=directory, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)['findings'], [])

    def test_single_line_hunk_reports_the_correct_line(self):
        diff = 'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n@@ -1 +1 @@\n-old\n+debugger;\n'
        findings = analyze_diff(diff)
        self.assertEqual(findings[0]['line'], 1)

    def test_catch_with_context_handler_is_not_reported_as_empty(self):
        diff = (
            'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n'
            '@@ -1 +1,3 @@\n+} catch (error) {\n handleError(error);\n+}\n'
        )
        findings = analyze_diff(diff)
        self.assertFalse(any(item['trap'] == 'Swallowed Exception' for item in findings))

    def test_empty_catch_with_context_closing_brace_is_reported(self):
        diff = (
            'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n'
            '@@ -1 +1,3 @@\n+} catch (error) {\n+  // ignored\n }\n'
        )
        findings = analyze_diff(diff)
        swallowed = [item for item in findings if item['trap'] == 'Swallowed Exception']
        self.assertEqual(len(swallowed), 1)
        self.assertEqual(swallowed[0]['line'], 1)

    def test_empty_catch_with_comment_on_closing_brace_is_reported(self):
        diff = (
            'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n'
            '@@ -1 +1,3 @@\n+} catch (error) {\n+  // ignored\n } // end handler\n'
        )
        swallowed = [item for item in analyze_diff(diff) if item['trap'] == 'Swallowed Exception']
        self.assertEqual(len(swallowed), 1)

    def test_inline_catch_does_not_mark_later_brace_as_empty_catch(self):
        diff = (
            'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n'
            '@@ -0,0 +1,2 @@\n+} catch (error) { handleError(error); }\n+}\n'
        )
        findings = analyze_diff(diff)
        self.assertFalse(any(item['trap'] == 'Swallowed Exception' for item in findings))

    def test_removed_handler_leaving_an_empty_catch_is_reported(self):
        diff = (
            'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n'
            '@@ -1,3 +1,2 @@\n } catch (error) {\n-  handleError(error);\n }\n'
        )
        swallowed = [item for item in analyze_diff(diff) if item['trap'] == 'Swallowed Exception']
        self.assertEqual(len(swallowed), 1)
        self.assertEqual(swallowed[0]['line'], 1)

    def test_unchanged_empty_catch_is_not_reported(self):
        diff = (
            'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n'
            '@@ -1,2 +1,3 @@\n } catch (error) {\n }\n+nextStep();\n'
        )
        self.assertFalse(any(item['trap'] == 'Swallowed Exception' for item in analyze_diff(diff)))

    def test_inline_empty_catch_is_reported_once(self):
        diff = (
            'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n'
            '@@ -0,0 +1,2 @@\n+} catch (error) {}\n+}\n'
        )
        swallowed = [item for item in analyze_diff(diff) if item['trap'] == 'Swallowed Exception']
        self.assertEqual(len(swallowed), 1)

    def test_git_failure_is_not_a_clean_diff(self):
        import subprocess
        import tempfile
        script = os.path.abspath(__import__('diffdoctor').__file__)
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, script], cwd=directory,
                                    capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Error running git diff', result.stderr)

    def test_missing_diff_file_is_an_error(self):
        import subprocess
        script = os.path.abspath(__import__('diffdoctor').__file__)
        result = subprocess.run([sys.executable, script, '--diff-file', '/missing.patch'],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('diff file not found', result.stderr)

    def test_conflicting_output_formats_are_rejected(self):
        import subprocess
        script = os.path.abspath(__import__('diffdoctor').__file__)
        result = subprocess.run([sys.executable, script, '--json', '--markdown'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('not allowed with argument', result.stderr)

    def test_secret_is_redacted_in_other_findings_on_the_same_line(self):
        dummy_secret = 'sk' + '_live_' + '999999999999999999999999'
        diff = f'diff --git a/a.js b/a.js\n--- a/a.js\n+++ b/a.js\n@@ -1 +1 @@\n-old\n+console.log("{dummy_secret}");\n'
        findings = analyze_diff(diff)
        self.assertTrue(any(item['trap'] == 'Debug Debris' for item in findings))
        self.assertNotIn(dummy_secret, str(findings))

    def test_clean_diff_json_is_machine_readable(self):
        import json
        import subprocess
        from unittest.mock import patch
        from diffdoctor import main
        from io import StringIO
        result = subprocess.CompletedProcess(['git', 'diff'], 0, stdout='', stderr='')
        with patch('sys.argv', ['diffdoctor', '--json']), \
             patch('diffdoctor.subprocess.run', return_value=result), \
             patch('sys.stdout', new_callable=StringIO) as output, \
             self.assertRaises(SystemExit) as exit_status:
            main()
        self.assertEqual(exit_status.exception.code, 0)
        self.assertEqual(json.loads(output.getvalue())['findings'], [])

if __name__ == '__main__':
    unittest.main()
