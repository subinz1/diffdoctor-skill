# 📋 DiffDoctor — Roadmap & Tomorrow's Action Items

## ✅ Phase 1: Core Architecture (Today)
- [x] Initial project setup & directory structure
- [x] Universal `SKILL.md` specification compliant with Claude Code, Cursor, and Cline
- [x] Zero-dependency Python diff auditor (`scripts/diffdoctor.py`) supporting git diffs and `.patch` files
- [x] The 6 Classic AI Traps reference guide (`references/AI_REVIEW_TRAPS.md`)
- [x] Real-world diff fixtures: `fixtures/trapped_diff.patch` vs `fixtures/healthy_diff.patch`
- [x] Automated unit test suite verifying trap detection (`tests/test_diffdoctor.py`)

## 🚀 Phase 2: Advanced Features (Tomorrow's Sprint)
- [ ] Direct GitHub Actions PR bot that posts diagnostic comments on incoming pull requests
- [ ] LLM-assisted semantic diff summarizer: "Explain the architectural risk in 2 sentences"
- [ ] Auto-remedy generator: creates a companion git commit fixing swallowed errors and test theater
- [ ] IDE inline annotations for VS Code and Cursor
