#!/usr/bin/env python3
"""
AI-Guard - Unified Developer Quality & Anti-Trap Suite
Combines TokenLock (design tokens), DiffDoctor (review triage), and CodeScout (anti-duplication).
"""

import os
import sys
import json
import argparse
import subprocess
import shlex

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(SCRIPT_DIR)
WORKSPACES_ROOT = os.path.dirname(PARENT_DIR)

TOKENLOCK_PY = os.path.join(WORKSPACES_ROOT, 'tokenlock-skill', 'scripts', 'tokenlock.py')
STATEGUARD_PY = os.path.join(WORKSPACES_ROOT, 'stateguard-skill', 'scripts', 'stateguard.py')
DIFFDOCTOR_PY = os.path.join(WORKSPACES_ROOT, 'diffdoctor-skill', 'scripts', 'diffdoctor.py')
CODESCOUT_PY = os.path.join(WORKSPACES_ROOT, 'codescout-skill', 'scripts', 'codescout.py')
PACKGUARD_PY = os.path.join(WORKSPACES_ROOT, 'packguard-skill', 'scripts', 'packguard.py')



class Style:
    RESET = '\033[0m'
    BOLD = '\033[1m'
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

def run_subcommand(tool_script: str, args: list):
    cmd = [sys.executable, tool_script] + args
    res = subprocess.run(cmd)
    sys.exit(res.returncode)

def run_json_audit(name: str, script: str, args: list, cwd: str = None):
    if not os.path.isfile(script):
        print(f"Error: {name} is not installed at {script}", file=sys.stderr)
        sys.exit(2)
    result = subprocess.run([sys.executable, script] + args, cwd=cwd,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode not in (0, 1):
        print(f"Error: {name} could not complete its audit: {result.stderr.strip()}", file=sys.stderr)
        sys.exit(2)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        print(f"Error: {name} did not return valid audit results", file=sys.stderr)
        sys.exit(2)

def run_unified_audit(target_dir: str, json_mode: bool = False, use_color: bool = True):
    token_violations = run_json_audit('TokenLock', TOKENLOCK_PY, ['--path', target_dir, '--json'])
    state_data = run_json_audit('StateGuard', STATEGUARD_PY, [target_dir, '--json'])
    state_violations = state_data['violations']
    diff_data = run_json_audit('DiffDoctor', DIFFDOCTOR_PY, ['--json'], cwd=target_dir)
    scout_dupes = run_json_audit('CodeScout', CODESCOUT_PY, ['--dir', target_dir, '--audit', '--json'])
    pack_data = run_json_audit('PackGuard', PACKGUARD_PY, ['audit', target_dir, '--offline', '--json'])
    if not {'passed', 'unverified', 'errors'}.issubset(pack_data):
        print('Error: PackGuard must report unverified packages and manifest errors; update PackGuard.', file=sys.stderr)
        sys.exit(2)
    hallucinated_pkgs = pack_data['hallucinated']
    typosquat_pkgs = pack_data['typosquats']
    unverified_pkgs = pack_data['unverified']
    pack_passed = pack_data['passed']

    # Score calculation (0 - 100)
    score = 100
    score -= min(25, len(token_violations) * 5)
    score -= min(25, len(state_violations) * 5)
    critical_traps = sum(1 for f in diff_data.get('findings', []) if f.get('severity') == 'critical')
    warnings = sum(1 for f in diff_data.get('findings', []) if f.get('severity') == 'warning')
    score -= (critical_traps * 20 + warnings * 5)
    score -= min(20, len(scout_dupes) * 10)
    score -= (hallucinated_pkgs * 25 + typosquat_pkgs * 10)
    score -= min(20, unverified_pkgs * 5 + len(pack_data.get('errors', [])) * 10)
    score = max(0, score)
    passed = (score >= 80 and pack_passed and not token_violations
              and not state_violations and critical_traps == 0)

    report = {
        'overall_health_score': score,
        'passed': passed,
        'tokenlock': {
            'violations_count': len(token_violations),
            'status': 'PASS' if not token_violations else 'FAIL',
        },
        'stateguard': {
            'violations_count': len(state_violations),
            'status': 'PASS' if not state_violations else 'FAIL',
        },
        'diffdoctor': {
            'grade': diff_data.get('grade', 'A'),
            'critical_traps': critical_traps,
            'warnings': warnings,
        },
        'codescout': {
            'duplicate_functions': len(scout_dupes),
            'status': 'PASS' if not scout_dupes else 'WARN',
        },
        'packguard': {
            'hallucinated': hallucinated_pkgs,
            'typosquats': typosquat_pkgs,
            'unverified': unverified_pkgs,
            'errors': pack_data.get('errors', []),
            'status': 'PASS' if pack_passed else 'FAIL',
        }
    }

    if json_mode:
        print(json.dumps(report, indent=2))
        sys.exit(0 if passed else 1)

    # Terminal Report Card
    score_color = Style.GREEN if score >= 85 else (Style.YELLOW if score >= 65 else Style.RED)
    banner = color(f"🛡️ AI-Guard 360° Quality Score: {score}/100", Style.BOLD, score_color, enabled=use_color)
    print(f"\n{banner}\n" + "=" * 60)

    # TokenLock section
    tl_icon = color("✅ [PASS]", Style.GREEN, enabled=use_color) if not token_violations else color(f"❌ [{len(token_violations)} DRIFT]", Style.RED, enabled=use_color)
    print(f"  • Design System (TokenLock) : {tl_icon}")

    # StateGuard section
    sg_icon = color("✅ [PASS]", Style.GREEN, enabled=use_color) if not state_violations else color(f"❌ [{len(state_violations)} SLOP]", Style.RED, enabled=use_color)
    print(f"  • UI Lifecycle (StateGuard) : {sg_icon}")

    # DiffDoctor section
    dd_grade = diff_data.get('grade', 'A')
    dd_color = Style.GREEN if dd_grade == 'A' else (Style.YELLOW if dd_grade == 'B' else Style.RED)
    dd_icon = color(f"Grade {dd_grade}", Style.BOLD, dd_color, enabled=use_color)
    print(f"  • AI Code Review (DiffDoctor): {dd_icon} ({critical_traps} critical, {warnings} warnings)")

    # CodeScout section
    cs_icon = color("✅ [0 DUPES]", Style.GREEN, enabled=use_color) if not scout_dupes else color(f"⚠️ [{len(scout_dupes)} DUPES]", Style.YELLOW, enabled=use_color)
    print(f"  • Code Reuse (CodeScout)     : {cs_icon}")

    # PackGuard section
    if pack_passed:
        pg_icon = color("✅ [PASS]", Style.GREEN, enabled=use_color)
    else:
        pg_icon = color(f"❌ [{hallucinated_pkgs} HALLUCINATED, {typosquat_pkgs} TYPOSQUAT, {unverified_pkgs} UNVERIFIED]", Style.RED, enabled=use_color)
    print(f"  • Registry Guard (PackGuard) : {pg_icon}")

    print("=" * 60 + "\n")
    sys.exit(0 if passed else 1)

def install_all_hooks(target_dir: str = '.'):
    hook_dir = os.path.join(target_dir, '.git', 'hooks')
    if not os.path.isdir(hook_dir):
        print("Error: Git hooks directory not found.", file=sys.stderr)
        return False
    commands = [
        (TOKENLOCK_PY, ['--path', '.']),
        (STATEGUARD_PY, ['.']),
        (DIFFDOCTOR_PY, []),
        (CODESCOUT_PY, ['--audit']),
        (PACKGUARD_PY, ['audit', '--offline']),
    ]
    missing = [script for script, _ in commands if not os.path.isfile(script)]
    if missing:
        print(f"Error: skill scripts are missing: {', '.join(missing)}", file=sys.stderr)
        return False
    hook_path = os.path.join(hook_dir, 'pre-commit')
    lines = ['#!/bin/sh', 'set -e', 'export CI=1']
    lines.extend(' '.join(shlex.quote(part) for part in [sys.executable, script, *args])
                 for script, args in commands)
    try:
        with open(hook_path, 'x', encoding='utf-8') as hook:
            hook.write('\n'.join(lines) + '\n')
    except FileExistsError:
        print(f"Error: '{hook_path}' already exists; leaving it unchanged.", file=sys.stderr)
        return False
    os.chmod(hook_path, 0o755)
    print(f"✅ Installed AI-Guard pre-commit hook to '{hook_path}'")
    return True

def main():
    if len(sys.argv) > 1:
        cmd = sys.argv[1].lower()
        if cmd in ('lock', 'tokenlock'):
            run_subcommand(TOKENLOCK_PY, sys.argv[2:])
        elif cmd in ('state', 'stateguard'):
            run_subcommand(STATEGUARD_PY, sys.argv[2:])
        elif cmd in ('doctor', 'diffdoctor'):
            run_subcommand(DIFFDOCTOR_PY, sys.argv[2:])
        elif cmd in ('scout', 'codescout'):
            run_subcommand(CODESCOUT_PY, sys.argv[2:])
        elif cmd in ('pack', 'packguard'):
            run_subcommand(PACKGUARD_PY, sys.argv[2:])
        elif cmd == 'install-hooks':
            sys.exit(0 if install_all_hooks(sys.argv[2] if len(sys.argv) > 2 else '.') else 1)
        elif cmd == 'audit':
            target = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('-') else '.'
            json_mode = '--json' in sys.argv
            run_unified_audit(target, json_mode=json_mode)

    # Default: Run unified audit on current directory
    run_unified_audit('.')


if __name__ == '__main__':
    main()
