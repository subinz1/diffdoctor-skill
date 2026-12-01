# 🩺 DiffDoctor — The AI Code Review & Anti-Trap Triage Skill

**DiffDoctor** is an open-standard Agent Skill (`SKILL.md`) that solves the **441% code review bottleneck**. It inspects pull requests, git diffs, and AI modifications for the **6 Classic AI Traps** before code ever reaches a human reviewer or production CI.

---

## 🚨 The Bottleneck DiffDoctor Solves

Recent 2026 data across 8.1M PRs (LinearB & Faros AI) found that code review time skyrocketed by **441.5%** because AI agents frequently output code that looks plausible at a glance but contains subtle traps:
1. **Test Theater**: AI replaces rigorous assertions with weak tautologies (e.g., `expect(result).toBeTruthy()`), suppresses type errors (`@ts-ignore`, `as any`), or skips failing tests (`it.skip`) to fake green CI.
2. **Swallowed Exceptions**: Empty `catch (e) {}` blocks that mask critical runtime crashes.
3. **Hallucinated Dependencies**: Imports referencing packages or functions that do not exist.
4. **Unintended Scope Creep**: Silent modifications to unrelated files, lockfiles, or configurations.
5. **Missing Edge States**: Lists and views that render dead blanks when data is empty or when network calls fail.

---

## ⚡ How DiffDoctor Works

1. **Diff Ingestion**: Inspects the active git staging area (`git diff HEAD`), a patch file, or GitHub PR branch.
2. **Static Trap Analysis**: Scans line-by-line additions and deletions across TypeScript, Python, Go, Rust, Java, and Dart.
3. **AI Safety Scorecard**: Assigns a letter grade (A to F) based on risk factors and provides precise line-level remediation instructions.


---

## 🚀 Quick Install & Usage

### 1. Claude Code
Install into your project's local skills directory:
```bash
git clone https://github.com/subinz1/diffdoctor-skill.git .claude/skills/diffdoctor
```

### 2. Cursor / Codex CLI / Cline
Copy `SKILL.md` into your project's `.cursor/rules/`, `.cursor/skills/`, or root directory.

### 3. Standalone Git Diff Audit
Run before committing or submitting a PR:
```bash
python3 scripts/diffdoctor.py
```
Or audit a specific `.patch` file:
```bash
python3 scripts/diffdoctor.py --diff-file my_pr.patch --json
```

---

## 📄 License
MIT © [Subin George](https://github.com/subinz1)

