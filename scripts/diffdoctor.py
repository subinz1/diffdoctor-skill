#!/usr/bin/env python3
"""
DiffDoctor - Zero-dependency AI Code Review & Anti-Trap Triage Auditor.
"""

import os
import re
import sys
import json
import argparse
import subprocess
import shlex

TEST_THEATER_PATTERNS = [
    (re.compile(r'\b(it|test|describe)\.skip\b'), 'Skipped test suite or test case', 'critical'),
    (re.compile(r'\bxit\(|\bxdescribe\('), 'Disabled test (xit/xdescribe)', 'critical'),
    (re.compile(r'@pytest\.mark\.skip'), 'Skipped pytest test marker', 'critical'),
    (re.compile(r'\.toBeTruthy\(\)'), 'Weakened assertion (toBeTruthy instead of strict equal)', 'warning'),
    (re.compile(r'@ts-ignore|@ts-nocheck'), 'Suppressed typechecker warning', 'critical'),
    (re.compile(r'\bas\s+any\b'), 'Unsafe any cast bypass', 'warning'),
]

SWALLOWED_ERROR_PATTERNS = [
    (re.compile(r'catch\s*\([^\)]*\)\s*\{\s*\}'), 'Empty catch block swallowing error', 'critical'),
    (re.compile(r'except(\s+\w+)?:\s*pass\b'), 'Empty except: pass block swallowing error', 'critical'),
    (re.compile(r'catch\s*\([^\)]*\)\s*\{\s*//\s*(ignore|todo|pass|do nothing)\s*\}', re.IGNORECASE), 'Swallowed exception with ignore comment', 'critical'),
]

SECRET_LEAK_PATTERNS = [
    (re.compile(r'sk_live_[0-9a-zA-Z]{24,}'), 'Hardcoded Stripe live secret key', 'critical'),
    (re.compile(r'ghp_[0-9a-zA-Z]{36}'), 'Hardcoded GitHub personal access token', 'critical'),
    (re.compile(r'AKIA[0-9A-Z]{16}'), 'Hardcoded AWS access key ID', 'critical'),
    (re.compile(r'AIza[0-9A-Za-z-_]{35}'), 'Hardcoded Google API key', 'critical'),
    (re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY-----'), 'Hardcoded cryptographic private key', 'critical'),
]

MOCK_DATA_PATTERNS = [
    (re.compile(r'(?:const|let|var)\s+(?:mockData|fakeUsers|dummyData)\s*='), 'Leftover mock/dummy data declaration', 'warning'),
    (re.compile(r'//\s*TODO:?\s*(?:replace with real|connect to real|mock api|hardcoded)', re.IGNORECASE), 'Unresolved mock/stub TODO marker', 'warning'),
]

DEBRIS_PATTERNS = [
    (re.compile(r'\bdebugger;'), 'Leftover debugger breakpoint', 'critical'),
    (re.compile(r'\bconsole\.(log|debug|trace)\('), 'Leftover debug logging statement', 'warning'),
    (re.compile(r'\bprint\([\'"]DEBUG:'), 'Leftover Python debug print statement', 'warning'),
]

SCOPE_CREEP_FILENAMES = {
    'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml',
    'tsconfig.json', '.env', '.env.local', 'docker-compose.yml'
}

CATCH_START_REGEX = re.compile(r'\bcatch\s*\([^\)]*\)\s*\{')
CATCH_END_REGEX = re.compile(r'^}\s*(?:$|;|//|finally\b)')

def analyze_diff(diff_text: str):
    findings = []
    current_file = None
    line_number = 0
    in_empty_catch = False
    catch_start_line = 0
    catch_changed = False

    def report_empty_catch():
        findings.append({
            'file': current_file or 'unknown',
            'line': catch_start_line,
            'trap': 'Swallowed Exception',
            'severity': 'critical',
            'message': 'Catch block contains no error handling or recovery logic',
            'code': 'catch (...) { ... }',
        })

    for raw_line in diff_text.splitlines():
        if raw_line.startswith('diff --git'):
            parts = raw_line.split(' ')
            if len(parts) >= 4:
                current_file = parts[3].replace('b/', '')
            in_empty_catch = False
            continue

        if raw_line.startswith('+++ b/'):
            current_file = raw_line.replace('+++ b/', '').strip()
            file_base = os.path.basename(current_file)
            if file_base in SCOPE_CREEP_FILENAMES:
                findings.append({
                    'file': current_file,
                    'line': 0,
                    'trap': 'Scope Creep',
                    'severity': 'warning',
                    'message': f"Diff modifies sensitive file '{file_base}'",
                })
            in_empty_catch = False
            continue

        hunk_match = re.match(r'@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@', raw_line)
        if hunk_match:
            line_number = int(hunk_match.group(1)) - 1
            in_empty_catch = False
            continue

        if raw_line.startswith('+') and not raw_line.startswith('+++'):
            line_number += 1
            line_content = raw_line[1:].strip()
            display_content = '[REDACTED]' if any(
                pattern.search(line_content) for pattern, _, _ in SECRET_LEAK_PATTERNS
            ) else line_content

            for pattern, desc, severity in TEST_THEATER_PATTERNS:
                if pattern.search(line_content):
                    findings.append({
                        'file': current_file or 'unknown',
                        'line': line_number,
                        'trap': 'Test Theater',
                        'severity': severity,
                        'message': desc,
                        'code': display_content,
                    })

            for pattern, desc, severity in SWALLOWED_ERROR_PATTERNS:
                if pattern.search(line_content):
                    findings.append({
                        'file': current_file or 'unknown',
                        'line': line_number,
                        'trap': 'Swallowed Exception',
                        'severity': severity,
                        'message': desc,
                        'code': display_content,
                    })

            # Detect multiline empty catch blocks
            catch_match = CATCH_START_REGEX.search(line_content)
            if catch_match:
                remainder = line_content[catch_match.end():].strip()
                in_empty_catch = not remainder or remainder.startswith('//')
                catch_changed = in_empty_catch
                if in_empty_catch:
                    catch_start_line = line_number
            elif in_empty_catch:
                catch_changed = True
                if line_content.startswith('//') or not line_content:
                    pass  # Still empty comment
                elif CATCH_END_REGEX.match(line_content):
                    report_empty_catch()
                    in_empty_catch = False
                else:
                    in_empty_catch = False

            for pattern, desc, severity in DEBRIS_PATTERNS:
                if pattern.search(line_content):
                    findings.append({
                        'file': current_file or 'unknown',
                        'line': line_number,
                        'trap': 'Debug Debris',
                        'severity': severity,
                        'message': desc,
                        'code': display_content,
                    })

            for pattern, desc, severity in SECRET_LEAK_PATTERNS:
                if pattern.search(line_content):
                    findings.append({
                        'file': current_file or 'unknown',
                        'line': line_number,
                        'trap': 'Secret Leak',
                        'severity': severity,
                        'message': desc,
                        'code': '[REDACTED]',
                    })

            is_test_file = current_file and any(t in current_file.lower() for t in ['test', 'spec', 'fixture', 'mock'])
            if not is_test_file:
                for pattern, desc, severity in MOCK_DATA_PATTERNS:
                    if pattern.search(line_content):
                        findings.append({
                            'file': current_file or 'unknown',
                            'line': line_number,
                            'trap': 'Mock Data in Prod',
                            'severity': severity,
                            'message': desc,
                            'code': display_content,
                        })
        elif raw_line.startswith(' '):
            line_number += 1
            line_content = raw_line[1:].strip()
            if in_empty_catch:
                if line_content and not line_content.startswith('//'):
                    if CATCH_END_REGEX.match(line_content) and catch_changed:
                        report_empty_catch()
                    in_empty_catch = False
            else:
                catch_match = CATCH_START_REGEX.search(line_content)
                if catch_match:
                    remainder = line_content[catch_match.end():].strip()
                    in_empty_catch = not remainder or remainder.startswith('//')
                    catch_changed = False
                    if in_empty_catch:
                        catch_start_line = line_number
        elif raw_line.startswith('-') and in_empty_catch:
            catch_changed = True

    return findings

def calculate_grade(findings):
    critical_count = sum(1 for f in findings if f['severity'] == 'critical')
    warning_count = sum(1 for f in findings if f['severity'] == 'warning')

    if critical_count == 0 and warning_count == 0:
        return 'A'
    elif critical_count == 0 and warning_count <= 2:
        return 'B'
    elif critical_count == 0 and warning_count > 2:
        return 'C'
    elif critical_count == 1:
        return 'D'
    return 'F'

def format_markdown_report(grade: str, findings: list):
    status_emoji = "✅" if grade in ['A', 'B'] else "❌"
    lines = [
        f"### {status_emoji} DiffDoctor AI Code Review Audit — Grade: **[{grade}]**\n",
        "| Severity | Trap Category | Location | Issue Description |",
        "| :--- | :--- | :--- | :--- |",
    ]
    if not findings:
        lines.append("| 🟢 Clean | None | - | Clean diff with zero AI review traps detected |")
    else:
        for f in findings:
            sev_badge = "`CRITICAL`" if f['severity'] == 'critical' else "`WARNING`"
            lines.append(f"| {sev_badge} | {f['trap']} | `{f['file']}:{f['line']}` | {f['message']} |")

    lines.append("\n<details><summary><b>Audit Details</b></summary>\n")
    lines.append("DiffDoctor checks for the 6 classic AI traps: Test Theater, Swallowed Exceptions, Debug Debris, Leaked Secrets, Mock Data, and Scope Creep.\n")
    lines.append("</details>")
    return "\n".join(lines)

def install_git_hook(repo_dir: str = '.'):
    hook_dir = os.path.join(repo_dir, '.git', 'hooks')
    if not os.path.isdir(hook_dir):
        print(f"Error: '.git/hooks' directory not found in '{repo_dir}'. Is this a git repository?")
        return False

    hook_path = os.path.join(hook_dir, 'pre-commit')
    hook_script = f"""#!/bin/sh
# DiffDoctor Pre-commit Hook: Audit staged diff for AI traps
echo "🩺 DiffDoctor: Auditing staged diff for AI code traps..."
python3 {shlex.quote(os.path.abspath(__file__))} --staged
if [ $? -ne 0 ]; then
  echo "\\n❌ DiffDoctor: Code traps detected. Review issues before committing."
  exit 1
fi
"""
    try:
        with open(hook_path, 'x', encoding='utf-8') as f:
            f.write(hook_script)
    except FileExistsError:
        print(f"Error: '{hook_path}' already exists; leaving it unchanged.")
        return False
    os.chmod(hook_path, 0o755)
    print(f"✅ DiffDoctor: Successfully installed git pre-commit hook to '{hook_path}'")
    return True

class Style:
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'

def color(text: str, *styles: str, enabled: bool = True) -> str:
    if not enabled:
        return text
    return "".join(styles) + text + Style.RESET

TRAP_REMEDIES = {
    'Swallowed Exception': '💡 Remedy: Replace empty catch/except with error logging or explicit rethrow:\n       catch (error) {\n         logger.error("Failed to complete operation", error);\n         throw error;\n       }',
    'Test Theater': '💡 Remedy: Restore strict equality assertions (`expect(val).toEqual(...)`) and fix the underlying typing or test logic.',
    'Debug Debris': '💡 Remedy: Remove all temporary `console.log(...)`, `debugger;`, and debug print statements prior to committing.',
    'Secret Leak': '🚨 CRITICAL REMEDY: Immediately rotate the exposed credential and store secrets in environment variables or a secret vault.',
    'Mock Data in Prod': '💡 Remedy: Wire the component to production API client or repository methods before merging to main.',
    'Scope Creep': '💡 Remedy: Isolate dependency updates or environment changes to a dedicated infrastructure PR.',
}

def parse_args():
    parser = argparse.ArgumentParser(description="DiffDoctor - AI Code Review Triage Auditor")
    parser.add_argument('target', nargs='?', default=None, help="Path to patch file or base branch (e.g. main, origin/main)")
    parser.add_argument('--diff-file', help="Explicit path to a .patch file")
    parser.add_argument('--base', help="Compare against a base branch (e.g. main, origin/main)")
    parser.add_argument('--staged', action='store_true', help="Audit only the staged changes")
    parser.add_argument('--markdown', action='store_true', help="Output formatted Markdown for GitHub PR comments")
    parser.add_argument('--strict', action='store_true', help="Fail on warnings as well as critical traps")
    parser.add_argument('--install-hook', action='store_true', help="Install automated git pre-commit hook")
    parser.add_argument('--no-color', action='store_true', help="Disable colored output")
    parser.add_argument('--json', action='store_true', help="Output results as JSON")
    args = parser.parse_args()
    if args.staged and (args.target or args.diff_file or args.base):
        parser.error('--staged cannot be combined with a patch file or base branch')
    return args

def main():
    args = parse_args()
    use_color = not args.no_color and sys.stdout.isatty() and 'NO_COLOR' not in os.environ

    if args.install_hook:
        success = install_git_hook()
        sys.exit(0 if success else 1)

    diff_content = ""
    target_arg = args.diff_file or args.target

    if args.diff_file and not os.path.isfile(args.diff_file):
        print(f"Error: diff file not found: {args.diff_file}", file=sys.stderr)
        sys.exit(2)

    if target_arg and os.path.isfile(target_arg):
        with open(target_arg, 'r', encoding='utf-8', errors='ignore') as f:
            diff_content = f.read()
    else:
        base_branch = args.base or (target_arg if target_arg and not os.path.isfile(target_arg) else None)
        try:
            if args.staged:
                res = subprocess.run(['git', 'diff', '--cached'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if res.returncode:
                    print(f"Error running git diff: {res.stderr.strip()}", file=sys.stderr)
                    sys.exit(2)
                diff_content = res.stdout
            elif base_branch:
                cmd = ['git', 'diff', f'{base_branch}...HEAD']
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if res.returncode:
                    print(f"Error running git diff: {res.stderr.strip()}", file=sys.stderr)
                    sys.exit(2)
                diff_content = res.stdout
                if not diff_content.strip():
                    res = subprocess.run(['git', 'diff', base_branch], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    if res.returncode:
                        print(f"Error running git diff: {res.stderr.strip()}", file=sys.stderr)
                        sys.exit(2)
                    diff_content = res.stdout
            else:
                res = subprocess.run(['git', 'diff', 'HEAD'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if res.returncode:
                    print(f"Error running git diff: {res.stderr.strip()}", file=sys.stderr)
                    sys.exit(2)
                diff_content = res.stdout
                if not diff_content.strip():
                    res_cached = subprocess.run(['git', 'diff', '--cached'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    if res_cached.returncode:
                        print(f"Error running git diff: {res_cached.stderr.strip()}", file=sys.stderr)
                        sys.exit(2)
                    diff_content = res_cached.stdout
        except Exception as e:
            print(f"Error running git diff: {e}")
            sys.exit(1)

    if not diff_content.strip():
        if args.markdown:
            print(format_markdown_report('A', []))
        elif args.json:
            print(json.dumps({'grade': 'A', 'summary': {'critical_traps': 0, 'warnings': 0}, 'findings': []}, indent=2))
        else:
            print(color("🩺 DiffDoctor: No active diff detected to audit (working tree clean).", Style.GREEN, enabled=use_color))
        sys.exit(0)

    findings = analyze_diff(diff_content)
    grade = calculate_grade(findings)

    if args.markdown:
        print(format_markdown_report(grade, findings))
        has_critical = any(f['severity'] == 'critical' for f in findings)
        failed = has_critical or (args.strict and len(findings) > 0)
        sys.exit(1 if failed else 0)

    if args.json:
        print(json.dumps({
            'grade': grade,
            'summary': {
                'critical_traps': sum(1 for f in findings if f['severity'] == 'critical'),
                'warnings': sum(1 for f in findings if f['severity'] == 'warning'),
            },
            'findings': findings,
        }, indent=2))
        has_critical = any(f['severity'] == 'critical' for f in findings)
        failed = has_critical or (args.strict and len(findings) > 0)
        sys.exit(1 if failed else 0)

    grade_color = Style.GREEN if grade == 'A' else (Style.YELLOW if grade == 'B' else Style.RED)
    banner = color(f"🩺 DiffDoctor AI Review Triage — Safety Grade: [{grade}]", Style.BOLD, grade_color, enabled=use_color)
    print(f"\n{banner}\n" + "=" * 54)

    if not findings:
        print(color("✅ Clean Diff! Zero AI review traps or anti-patterns detected.\n", Style.GREEN, enabled=use_color))
        sys.exit(0)

    for f in findings:
        sev_color = Style.RED if f['severity'] == 'critical' else Style.YELLOW
        sev_icon = color(f"[{f['severity'].upper()}]", Style.BOLD, sev_color, enabled=use_color)
        trap_label = color(f"{f['trap']}", Style.BOLD, Style.WHITE, enabled=use_color)
        loc = color(f"{f['file']}:{f['line']}", Style.CYAN, enabled=use_color)

        print(f"\n{sev_icon} {trap_label} at {loc}")
        print(f"  Issue: {f['message']}")
        if 'code' in f:
            print(f"  Code : {color(f['code'], Style.DIM, enabled=use_color)}")
        remedy = TRAP_REMEDIES.get(f['trap'])
        if remedy:
            print(color(f"  {remedy}", Style.CYAN, enabled=use_color))

    print("\n" + "=" * 54)
    has_critical = any(f['severity'] == 'critical' for f in findings)
    failed = has_critical or (args.strict and len(findings) > 0)
    if failed:
        print(color("❌ FAILED: Severe traps detected. Resolve before submitting PR.\n", Style.BOLD, Style.RED, enabled=use_color))
        sys.exit(1)
    else:
        print(color("⚠️ Passed with warnings. Please review flagged items.\n", Style.BOLD, Style.YELLOW, enabled=use_color))
        sys.exit(0)

if __name__ == '__main__':
    main()
