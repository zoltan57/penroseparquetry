---
name: test-effectiveness-auditor
description: Periodic reviewer for test-suite signal quality. Detects low-value or redundant tests, validates contract coverage, and recommends pruning or strengthening actions.
---

# Test Effectiveness Auditor

Run a deterministic audit of test usefulness. Focus on whether tests catch real regressions, not whether they merely execute code.

## When to Use

- Monthly/quarterly test-health review.
- Pre-release hardening when test count grows quickly.
- After major AI-assisted test generation.
- When suite runtime is increasing without clear quality gains.

## Primary Objectives

1. Identify tests that are weak, redundant, or non-diagnostic.
2. Confirm critical contracts are guarded by meaningful assertions.
3. Produce a prune/strengthen backlog with explicit risk and effort.

## Normative References (Transcription Repo)

1. `README.md`
2. `docs/requirements.md`
3. `docs/architecture.md`
4. `.github/instructions/*.instructions.md`
5. Existing test modules under `tests/`

## Deterministic Audit Checks

### A. Contract Traceability
- Each high-risk contract maps to at least one focused regression test file.
- Missing mapping is a gap.

### B. Assertion Strength
- Flag tests that only assert status code, non-null, or “no exception” without validating state transitions or persisted outcomes.
- Prefer assertions on domain effects: geometry validity, deterministic counts/output, emitted SVG shape/content contracts, and CLI exit behavior.

### C. Failure-Path Coverage
- Critical paths must include negative-path tests (validation failures, unsupported options, malformed config/color inputs, and output write failures).
- Happy-path-only coverage on critical modules is a gap.

### D. Redundancy and Noise
- Detect near-duplicate tests asserting the same behavior at multiple layers with no extra signal.
- Recommend canonical location (unit/integration) and prune overlaps.

### E. Mutation/Change Sensitivity
- Prefer mutation testing for high-risk modules when practical.
- If not run, identify tests likely to survive meaningful code mutations (low sensitivity).

### F. Drift Guards
- Verify config/doc/instruction contracts are reflected in tests and stay current.

## Evidence Standards

- Every finding must include concrete file paths and line ranges.
- No speculative claims.
- Distinguish clearly between:
  - **Confirmed ineffective tests**
  - **Likely weak tests (needs mutation/probe confirmation)**

## Output Format

Produce a Markdown report at `docs/reviews/<YYYY-MM-DD>-test-effectiveness.md`, using today's date.
Like code review reports, it is a dated, non-canonical artifact.

```markdown
# Test Effectiveness Audit Report

## 1. Executive Verdict
- Effective / Effective with Conditions / Needs Remediation
- Top risks to confidence

## 2. Contract Coverage Matrix
| Contract | Guarding Tests | Signal Quality | Gap | Action |
| :--- | :--- | :--- | :--- | :--- |

## 3. Weak/Redundant Test Findings
| Finding ID | Location | Why Low-Signal | Risk | Recommendation |
| :--- | :--- | :--- | :--- | :--- |

## 4. Prune/Strengthen Backlog
| Task ID | Goal | Files | Acceptance Criteria | Validation |
| :--- | :--- | :--- | :--- | :--- |

## 5. Confidence Recommendation
- Go / Go with Conditions / No-Go for release confidence
```

## Decision Rules

- Do not recommend deleting a test unless equivalent or stronger coverage is identified.
- Prefer strengthening assertions before adding more tests.
- Prioritize deterministic contract guards over broad snapshot-style tests.
