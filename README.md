# 🩺 DiffDoctor — The AI Code Review & Anti-Trap Triage Skill

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Standard: SKILL.md](https://img.shields.io/badge/Standard-SKILL.md-purple.svg)](https://agentskills.io)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero-emerald.svg)](#zero-dependencies)
[![Compatible: Claude Code | Cursor | Codex | Cline](https://img.shields.io/badge/Agents-Claude%20Code%20%7C%20Cursor%20%7C%20Codex%20%7C%20Cline-black.svg)](#-universal-agent-installation)

**DiffDoctor** is an Agent Skill (`SKILL.md`) and heuristic scanner for common patterns in Git diffs.

---

## 🚨 The Bottleneck

DiffDoctor highlights patterns that merit a closer look, such as skipped tests,
empty exception handlers, and debug statements. It can miss defects and flag
intentional code; a clean report is not a substitute for human review.
Empty-catch checks use context within each diff hunk and can miss code outside it.

---

## 💻 Quickstart & Terminal Audit

Run DiffDoctor against any active git diff, base branch, or `.patch` file with zero configuration:

```bash
# 1. Audit active git diff (staged + unstaged)
$ diffdoctor

# 2. Audit branch against main branch
$ diffdoctor origin/main

# 3. Audit a patch file
$ diffdoctor my_feature.patch

# 4. Generate GitHub PR review comment markdown
$ diffdoctor --markdown

# 5. Install automated pre-commit hook
$ diffdoctor --install-hook

# 6. Audit exactly what is staged for the next commit
$ diffdoctor --staged
```

The installed hook audits the staged index, including changes hidden by later
working-tree edits.

```
🩺 DiffDoctor AI Review Triage — Safety Grade: [F]
======================================================
  • [CRITICAL] Trap: Test Theater at test/billing.test.ts:20
    Issue: Skipped test suite or test case
    Code : it.skip('should charge customer accurately', async () => {
    💡 Remedy: Restore strict equality assertions (`expect(val).toEqual(...)`) and fix the underlying typing or test logic.

  • [CRITICAL] Trap: Swallowed Exception at src/services/billing.ts:15
    Issue: Catch block contains no error handling or recovery logic
    Code : catch (...) { ... }
    💡 Remedy: Replace empty catch/except with error logging or explicit rethrow:
       catch (error) {
         logger.error("Failed to complete operation", error);
         throw error;
       }

  • [WARNING] Trap: Debug Debris at src/services/billing.ts:13
    Issue: Leftover console.log debug statement
    Code : console.log("Charged:", result);
    💡 Remedy: Remove all temporary `console.log(...)`, `debugger;`, and debug print statements prior to committing.
================================================
❌ FAILED: Severe traps detected. Resolve before submitting PR.
```

---

## 🩺 The 6 Classic AI Traps Checked

| Category | Examples flagged |
|---|---|
| Test patterns | Skipped tests and selected assertion/type suppressions |
| Swallowed exceptions | Selected empty `catch` and `except` blocks |
| Debug debris | `debugger` and selected debug-print statements |
| Secret patterns | Selected credential formats, redacted in findings |
| Mock data | Selected mock declarations outside test files |
| Scope | Changes to selected configuration and lockfiles |

The scanner does not resolve imports or prove that UI states and existing
helpers were handled correctly.

The optional `ai-guard` combined audit requires all five skill scripts as
sibling repositories. Update PackGuard to a version that reports unverified
packages and manifest errors before using the combined audit.

---

## 🚀 Universal Agent Installation

### 1. Claude Code
Install directly into your project's skills directory:
```bash
git clone https://github.com/subinz1/diffdoctor-skill.git .claude/skills/diffdoctor
```

### 2. Cursor
Copy `SKILL.md` into `.cursor/rules/` or add to project rules.

### 3. Codex CLI & Cline
Clone into `.codex/skills/` or reference `SKILL.md` in your agent prompt.

### 4. Git Pre-Commit Hook
From the target repository, install a hook with the path to the skill:
```bash
python3 /path/to/diffdoctor/scripts/diffdoctor.py --install-hook
```
The installer leaves an existing hook unchanged.

### 5. GitHub Actions PR Gate
```yaml
name: DiffDoctor AI PR Audit
on: [pull_request]
jobs:
  diffdoctor:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: actions/checkout@v4
        with:
          repository: subinz1/diffdoctor-skill
          path: .diffdoctor-skill
      - run: python3 .diffdoctor-skill/scripts/diffdoctor.py --base origin/main
```

---

## ⚡ Zero Dependencies

DiffDoctor uses the Python standard library and requires no external npm or pip dependencies.

---

## 📂 Repository Structure

```
diffdoctor-skill/
├── SKILL.md                      # Universal Agent Skill specification
├── scripts/
│   └── diffdoctor.py             # Zero-dependency diff triage scanner
├── references/
│   └── AI_REVIEW_TRAPS.md        # Comprehensive 6 Classic AI Traps guide
├── fixtures/
│   ├── trapped_diff.patch        # Real-world diff exhibiting AI traps (Grade F)
│   └── healthy_diff.patch        # Hardened, production-ready diff (Grade A)
├── tests/
│   └── test_diffdoctor.py        # Automated unit test suite
├── package.json
├── LICENSE                       # MIT License
└── TODO.md                       # Phase 2 roadmap (GitHub PR bot, auto-remedy commit)
```

---

## 📄 License
MIT © [Subin George](https://github.com/subinz1)


