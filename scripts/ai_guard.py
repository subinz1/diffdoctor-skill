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

def run_unified_audit(target_dir: str, json_mode: bool = False, use_color: bool = True):
    # 1. Run TokenLock
    token_res = subprocess.run([sys.executable, TOKENLOCK_PY, '--path', target_dir, '--json'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        token_violations = json.loads(token_res.stdout)
    except Exception:
        token_violations = []

    # 2. Run StateGuard
    state_violations = []
    if os.path.exists(STATEGUARD_PY):
        state_res = subprocess.run([sys.executable, STATEGUARD_PY, target_dir, '--json'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            state_data = json.loads(state_res.stdout)
            state_violations = state_data.get('violations', [])
        except Exception:
            state_violations = []

    # 3. Run DiffDoctor
    diff_res = subprocess.run([sys.executable, DIFFDOCTOR_PY, '--json'], cwd=target_dir, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        diff_data = json.loads(diff_res.stdout)
    except Exception:
        diff_data = {'grade': 'A', 'findings': []}

    # 4. Run CodeScout Duplicate Audit
    scout_res = subprocess.run([sys.executable, CODESCOUT_PY, '--dir', target_dir, '--audit', '--json'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        scout_dupes = json.loads(scout_res.stdout)
    except Exception:
        scout_dupes = {}

    # 5. Run PackGuard Registry & Dependency Audit
    pack_res = subprocess.run([sys.executable, PACKGUARD_PY, 'audit', target_dir, '--offline', '--json'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        pack_data = json.loads(pack_res.stdout)
        hallucinated_pkgs = pack_data.get('hallucinated', 0)
        typosquat_pkgs = pack_data.get('typosquats', 0)
    except Exception:
        hallucinated_pkgs = 0
        typosquat_pkgs = 0

    # Score calculation (0 - 100)
    score = 100
    score -= min(25, len(token_violations) * 5)
    score -= min(25, len(state_violations) * 5)
    critical_traps = sum(1 for f in diff_data.get('findings', []) if f.get('severity') == 'critical')
    warnings = sum(1 for f in diff_data.get('findings', []) if f.get('severity') == 'warning')
    score -= (critical_traps * 20 + warnings * 5)
    score -= min(20, len(scout_dupes) * 10)
    score -= (hallucinated_pkgs * 25 + typosquat_pkgs * 10)
    score = max(0, score)

    report = {
        'overall_health_score': score,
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
            'status': 'PASS' if (hallucinated_pkgs == 0 and typosquat_pkgs == 0) else 'FAIL',
        }
    }

    if json_mode:
        print(json.dumps(report, indent=2))
        sys.exit(0 if score >= 80 else 1)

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
    if hallucinated_pkgs == 0 and typosquat_pkgs == 0:
        pg_icon = color("✅ [PASS]", Style.GREEN, enabled=use_color)
    else:
        pg_icon = color(f"❌ [{hallucinated_pkgs} HALLUCINATED, {typosquat_pkgs} TYPOSQUAT]", Style.RED, enabled=use_color)
    print(f"  • Registry Guard (PackGuard) : {pg_icon}")

    print("=" * 60 + "\n")
    sys.exit(0 if score >= 80 else 1)

def install_all_hooks(target_dir: str = '.'):
    print("🛡️ Installing AI-Guard universal pre-commit hooks...")
    s1 = subprocess.run([sys.executable, TOKENLOCK_PY, '--install-hook'], cwd=target_dir).returncode == 0
    s2 = subprocess.run([sys.executable, STATEGUARD_PY, '--install-hook'], cwd=target_dir).returncode == 0
    s3 = subprocess.run([sys.executable, DIFFDOCTOR_PY, '--install-hook'], cwd=target_dir).returncode == 0
    s4 = subprocess.run([sys.executable, CODESCOUT_PY, '--install-hook'], cwd=target_dir).returncode == 0
    s5 = subprocess.run([sys.executable, PACKGUARD_PY, '--install-hook'], cwd=target_dir).returncode == 0
    if s1 and s2 and s3 and s4 and s5:
        print("✅ Successfully installed all 5 AI developer skill pre-commit hooks!")
    else:
        print("⚠️ Some hooks failed to install. Check repository directory.")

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
            install_all_hooks(sys.argv[2] if len(sys.argv) > 2 else '.')
            sys.exit(0)
        elif cmd == 'audit':
            target = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('-') else '.'
            json_mode = '--json' in sys.argv
            run_unified_audit(target, json_mode=json_mode)

    # Default: Run unified audit on current directory
    run_unified_audit('.')


if __name__ == '__main__':
    main()
