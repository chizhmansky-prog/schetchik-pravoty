# Prediction Tracker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repo where Grok Bot drops daily JSON and a GitHub Action turns it into a ranked public page.

**Architecture:** Bot writes raw files to `data/`. `scripts/build.py` (stdlib only) validates, dedupes,
joins verdicts, ranks authors by Wilson lower bound and writes `docs/data.json`. `docs/index.html` renders it.

**Tech Stack:** Python 3.11+ stdlib, pytest, vanilla HTML/JS, GitHub Actions, GitHub Pages (/docs).

**Spec:** `docs/superpowers/specs/2026-12-06-schetchik-pravoty-design.md`

## Global Constraints
- No third-party runtime dependencies in `build.py`.
- Verdict values exactly: `right`, `wrong`, `unclear`.
- Authors need at least 3 resolved (right+wrong) predictions to be ranked (`MIN_RESOLVED = 3`).
- Bad input never crashes the build; it becomes a warning in `data.json`.

## Review Focus
- Empty `data/` (first day): page shows an empty state, build exits 0.
- Malformed JSON file from the bot: skipped with a warning naming the file.
- Same post collected on two days: counted once (first seen wins).
- Verdict for an unknown post: warning, ignored.
- Two verdicts for one post: latest `checked_at` wins.

---

### Task 1: build.py
**Files:** Create `scripts/build.py`, Test `tests/test_build.py`
**Interfaces:** Produces `post_id(url: str) -> str`, `wilson_lower(right: int, total: int, z=1.96) -> float`,
`build(data_dir: Path) -> dict` (keys: `generated_at, niches, predictions, leaderboard, stats, warnings`),
CLI `python scripts/build.py [data_dir] [out_file]`.
- [ ] Tests for the five Review Focus cases + ranking order + overdue status
- [ ] Implement, run `pytest -q`, expect all pass, commit

### Task 2: Bot routines and niches
**Files:** `ROUTINE.md`, `BACKFILL.md`, `niches/tech.yaml`, `niches/crypto.yaml` (enabled: false)
- [ ] Routine text uses exactly the data contract from the spec; commit

### Task 3: Page + Action
**Files:** `docs/index.html`, `.github/workflows/build.yml`
- [ ] Page renders `docs/data.json` built from `examples/data`; screenshot check; commit
