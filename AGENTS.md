# Project Agent Instructions (`bga-ark-nova-review`)

## 1. Standards Binding & Applicable EXP Sections

- **Standards Root**: `EXP_STANDARDS_ROOT` (environment variable; local default `~/Desktop/Exp`).
- **Primary Standards**: `<EXP_STANDARDS_ROOT>/AI_Engineering_Standards.md` (do not copy the full library into this repository; read only task-relevant sections on demand).
- **Applicable EXP Sections**:
  - `§0` Core Directives & Rules 1–12 (no silent exception suppression, single summary line for passed tests, read before modifying / ≤2 blind retries, Rule 5 three-part confirmation, Rule 10 doc allowlist, Rule 11 deterministic-first, Rule 12 three-filter rule).
  - `§1` & `§1.1` Minimal Requirements Brief & Session Continuity.
  - `§2.4` Delivery Documentation Style (copy-paste commands without `$`, bold UI elements, backticked code/paths, descriptive links).
  - `§5.2` File & Formatting Safety (`utf-8-sig` BOM handling, `NoneType` safety without raw `"None"` output).
  - `§7.1–§7.5` Risk-Based Verification, Bug Closed-Loop Fix, Anti-Decay Health Check, Dual-Loop Testing, Windows PowerShell piping safety (avoid early-closing pipes on verbose Python processes).
  - `§9` Applicable Kickoff Checklist items.
- **Not Applicable by Default** (skip unless task scope changes): `§3` LLM orchestration/RAG, `§4` cross-machine shared-state cache, `§5.1` enterprise REST/Jira APIs, `§6` concurrency pipelines, `Multi_Agent_Architecture_Guide.md`, `Unreal_Engine_AI_Development_Guide.md`.

## 2. Preserved Project Invariants & Collaboration Rules

- **Language Policy**: Reply to the user in Simplified Chinese (简体中文) unless English is explicitly requested. Keep code identifiers, comments, and commit messages in English. Respect this repository's bilingual documentation style.
- **Zero Python Dependencies**: `scripts/` must use Python 3.10+ standard library only (no `pip install` requirements).
- **Zero Personal Leaks**: Never commit local absolute paths, OS usernames, or personal BGA handles into tracked files. Enforced by `tests/test_parser.py::TestArkNovaParser::test_zero_personal_leaks_in_repo`.
- **Bookmarklet Build Constraint**: In `bookmarklets/src/*.js`, use `/* ... */` comments only (never `//` comments) so single-line bookmarklet minification stays valid. Always rebuild and syntax-check via `python scripts/build_bookmarklets.py`.
- **Bilingual Terminology & Card Detail Contract**: All *Ark Nova* game terms in parser output and Skill coaching reports must use bilingual `中文 (English)` format. Every cited card must include cost/strength, enclosure size (+ rock/water/special enclosure), prerequisites, and final effect, with `⚡ 忽略前置条件能力` flags where applicable (see `SKILL.md`).
- **Deterministic-First Analytics**: Prefer extending `scripts/parse_bga_log.py` for repeatable exact calculations (card lookup, crossing math, resource deltas) over ad-hoc throwaway Python scripts during reviews, while keeping changes proportionate.
- **BGA Compliance**: Operate only on the user's finished replay logs; preserve rate-limit random jitter (`2.5s–4s`), circuit breakers, and batch caps; never store or upload credentials, cookies, or tokens.
- **Test Reporting (EXP Rule 1)**: Output a single summary line when tests pass (e.g., `Ran 18 tests in 0.2s OK`); show concise failure slices on failure.
- **Document Convergence (EXP Rule 10)**: Do not create ad-hoc `PLAN_*.md`, `audit_*.md`, or scratchpad docs inside the repository.

## 3. Project Requirements Brief

- **Tool Name**: `bga-ark-nova-review`
- **Specific Business Problem to Solve**: Archive finished Board Game Arena (BGA) *Ark Nova* replay logs (with local folder deduplication and loss filtering) and parse them into structured bilingual metrics plus AI coaching reviews (including multiplayer `you vs winner` loss-gap diagnostics).
- **Where Does the Input Data Come From**: Logged-in BGA `/gamestats` or `/player` web pages (English `Game log` text), local `arknova_*.txt` replay files, and bundled `data/cards_db.json` (compiled from `Ender-Wiggin2019/Next-Ark-Nova-Cards`).
- **What is the Final Expected Output**: Local `arknova_<table_id>.txt` archives, structured Markdown or JSON reports from `scripts/parse_bga_log.py`, and Skill-guided strategic coaching reports.
- **Run Frequency**: Interactive / on-demand after finished BGA games; GitHub Actions CI runs on `push` / `pull_request` to `main` and `master`.
- **Data Volume Estimate**: Single replay (~15–60 KB `.txt`) or personal archive folders (~10–50 games observed locally); bookmarklet default batch limit `20`.
- **Special Requirements or Business Rules**: English BGA `Game log` input; bilingual `中文 (English)` game terms; UTF-8 BOM tolerance (`utf-8-sig`); `None`-safe rendering (`?` instead of `None`); BGA ToS rate-limit compliance; zero personal data in repo.
- **Target Environment & Platforms**: Windows / macOS / Linux with Python 3.10+ and Node.js 22+ (bookmarklet build/tests); Chrome or Edge for `File System Access API` (`showDirectoryPicker`), fallback browser downloads elsewhere.
- **Data Handling & Retention**: User replay logs stay local (`arknova_*.txt` is `.gitignore`d); no credentials/cookies stored or uploaded; `test_zero_personal_leaks_in_repo` guards public repository files.
- **Cost & Latency Budget**: Local parser and bookmarklets have zero API cost and sub-second execution. AI review token/model cost depends on the user's selected Antigravity model (unmeasured; no fixed budget configured).
- **Authorization Scope**:
  - Allowed within an authorized task: local repo reads/edits, offline `build_bookmarklets.py`, Python `unittest`, Node `test_bookmarklets.mjs`, `git diff --check`, and `install_skill.py` sync when Skill assets change.
  - Requires explicit user approval: `git commit`, `git push`, GitHub publication, live BGA browser automation, network refresh via `scripts/build_cards_db.py`, destructive deletion, or modifications to `<EXP_STANDARDS_ROOT>`.
- **Acceptance Criteria**:
  - `python scripts/build_bookmarklets.py` succeeds and passes Node syntax verification.
  - `python -m unittest discover -s tests` passes all tests (including `test_zero_personal_leaks_in_repo`).
  - `node tests/test_bookmarklets.mjs` passes all bookmarklet tests.
  - `git diff --check` reports no whitespace errors.
  - Global Skill copy matches repo via `python scripts/install_skill.py` whenever Skill assets change.
- **Verification Entrypoints**:
  - `python scripts/build_bookmarklets.py`
  - `python -m unittest discover -s tests`
  - `node tests/test_bookmarklets.mjs`
  - `git diff --check`
  - `python scripts/install_skill.py` (when Skill assets change)
- **Unknowns & Assumptions**:
  - Future BGA DOM stability is `Unknown` (not re-verified during offline checks).
  - Tournament map log phrasing beyond observed `Map T1` (e.g., `Map T2+`) is `Unknown`.
  - Fresh-session automatic loading of this root `AGENTS.md` in Antigravity has not yet been empirically tested inside this workspace (documented behavior only).
  - Non-English BGA `Game log` text is assumed unsupported (expects English `Game log`).
- **Instruction Loading & References**:
  - **Active Tool**: Antigravity.
  - **Documented Loading Mechanism**: Antigravity walks up from the active workspace CWD to the Git repo root and auto-loads `AGENTS.md` (per-file cap 24,000 bytes; 20,000-token aggregate rules budget, over-budget rules demote to path pointers).
  - **Observed Loading Limit**: When no active workspace is set (or after context compaction), read `AGENTS.md` explicitly; fresh-session workspace auto-load test is `Not yet run`.
  - **Skill Entrypoint**: `SKILL.md` (progressive disclosure; synced global copy at `~/.gemini/config/skills/bga-ark-nova-review`).
  - **References**: `README.md`, `references/review-framework.md`, `references/wanghouxiong-guide.md`, `.github/workflows/ci.yml`.
- **Task State & Ownership**:
  - No separate `IMPLEMENTATION_AUDIT.md` ledger is maintained for this lightweight repository (reuses Git history, GitHub Issues/CI, and this `AGENTS.md` to avoid document sprawl per EXP Rule 10). Initialize a canonical ledger only if multi-stage persistent tracking is later authorized with a named write-authorized maintainer.
