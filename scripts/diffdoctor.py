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

DEBRIS_PATTERNS = [
    (re.compile(r'\bdebugger;'), 'Leftover debugger breakpoint', 'critical'),
    (re.compile(r'\bconsole\.log\('), 'Leftover console.log debug statement', 'warning'),
]

SCOPE_CREEP_FILENAMES = {
    'package-lock.json', 'yarn.lock', 'pnpm-lock.yaml',
    'tsconfig.json', '.env', '.env.local', 'docker-compose.yml'
}

def analyze_diff(diff_text: str):
    findings = []
    current_file = None
    line_number = 0
    in_empty_catch = False
    catch_start_line = 0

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

        hunk_match = re.match(r'@@ -\d+,\d+ \+(\d+)', raw_line)
        if hunk_match:
            line_number = int(hunk_match.group(1)) - 1
            in_empty_catch = False
            continue

        if raw_line.startswith('+') and not raw_line.startswith('+++'):
            line_number += 1
            line_content = raw_line[1:].strip()

            for pattern, desc, severity in TEST_THEATER_PATTERNS:
                if pattern.search(line_content):
                    findings.append({
                        'file': current_file or 'unknown',
                        'line': line_number,
                        'trap': 'Test Theater',
                        'severity': severity,
                        'message': desc,
                        'code': line_content,
                    })

            for pattern, desc, severity in SWALLOWED_ERROR_PATTERNS:
                if pattern.search(line_content):
                    findings.append({
                        'file': current_file or 'unknown',
                        'line': line_number,
                        'trap': 'Swallowed Exception',
                        'severity': severity,
                        'message': desc,
                        'code': line_content,
                    })

            # Detect multiline empty catch blocks
            if re.search(r'\bcatch\s*\([^\)]*\)\s*\{', line_content):
                in_empty_catch = True
                catch_start_line = line_number
            elif in_empty_catch:
                if line_content.startswith('//') or not line_content:
                    pass  # Still empty comment
                elif line_content == '}':
                    findings.append({
                        'file': current_file or 'unknown',
                        'line': catch_start_line,
                        'trap': 'Swallowed Exception',
                        'severity': 'critical',
                        'message': 'Catch block contains no error handling or recovery logic',
                        'code': 'catch (...) { ... }',
                    })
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
                        'code': line_content,
                    })
        elif not raw_line.startswith('-'):
            line_number += 1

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

def main():
    parser = argparse.ArgumentParser(description="DiffDoctor - AI Code Review Triage Auditor")
    parser.add_argument('--diff-file', help="Path to a .patch file")
    parser.add_argument('--json', action='store_true', help="Output results as JSON")
    args = parser.parse_args()

    diff_content = ""
    if args.diff_file:
        if not os.path.isfile(args.diff_file):
            print(f"Error: Diff file '{args.diff_file}' not found.")
            sys.exit(1)
        with open(args.diff_file, 'r', encoding='utf-8', errors='ignore') as f:
            diff_content = f.read()
    else:
        try:
            res = subprocess.run(['git', 'diff', 'HEAD'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            diff_content = res.stdout
            if not diff_content.strip():
                res_cached = subprocess.run(['git', 'diff', '--cached'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                diff_content = res_cached.stdout
        except Exception as e:
            print(f"Error running git diff: {e}")
            sys.exit(1)

    if not diff_content.strip():
        print("🩺 DiffDoctor: No active diff detected to audit.")
        sys.exit(0)

    findings = analyze_diff(diff_content)
    grade = calculate_grade(findings)

    if args.json:
        print(json.dumps({'grade': grade, 'findings': findings}, indent=2))
        sys.exit(0 if grade in ['A', 'B'] else 1)

    print(f"\n🩺 DiffDoctor Report | Safety Grade: [{grade}]\n" + "=" * 48)

    if not findings:
        print("✅ Clean Diff! Zero AI anti-patterns or traps detected.")
        sys.exit(0)

    for f in findings:
        sev_icon = "🔴 [CRITICAL]" if f['severity'] == 'critical' else "🟡 [WARNING]"
        print(f"\n{sev_icon} {f['trap']} at {f['file']}:{f['line']}")
        print(f"  Issue: {f['message']}")
        if 'code' in f:
            print(f"  Code : {f['code']}")

    print("\n" + "=" * 48)
    if grade in ['D', 'F']:
        print("❌ FAILED: Severe traps detected. Resolve before submitting PR.\n")
        sys.exit(1)
    else:
        print("⚠️ Passed with warnings. Please review flagged items.\n")
        sys.exit(0)

if __name__ == '__main__':
    main()
