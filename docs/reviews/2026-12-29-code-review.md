# UI Architecture Review

**Repository target:** `C:\Github\penroseparquetry` (dashboard architecture)

**Target stack:** Python 3.12+, Shapely, standard-library HTTP server

**Review date:** 2026-12-29

**Baseline:** `README.md`, `docs/index.md`, `docs/requirements.md`,
`docs/architecture.md`, and `docs/cli_and_config.md`.

## 0. Verification Commands and Outcomes

| Command | Outcome |
| :--- | :--- |
| `uv run pytest -q tests\test_ui_smoke.py` | Pass: 4 passed in 2.35s. |
| `uv run pytest -q tests\test_config_contracts.py tests\test_pipeline_parity.py tests\test_svg_export_smoke.py` | Pass: 13 passed in 5.72s. |

This is a focused architecture assessment, not a full application or security
audit. No test failures were observed in the checks above.

## 1. Executive Summary

- **Verdict:** Sound for the reviewed boundaries; no split is needed solely to
  satisfy the reported metrics.
- The server is the strongest candidate for modest decomposition if its
  endpoint orchestration becomes difficult to maintain.
- Low-priority duplicated color normalization is a separate consolidation
  opportunity; it does not justify splitting the settings module.
- Confidence is limited to the inspected call sites and focused tests.

## 2. Executive Architecture Assessment

`ui.preview` delegates layout generation to shared core code
(`src/penroseparquetry/ui/preview.py:26`); dashboard state and settings adapt
editable UI values to core types. `ui.server` is the HTTP composition boundary.
Its broader imports are expected at that boundary, although its handler also
orchestrates several distinct endpoints.

The report at `.pyscn/reports/analyze_20261228_183414.html:2153` describes
dependency concerns and fan counts, while the package warning at line 2186
reports cohesion of 0.28. These heuristics do not themselves establish an
incorrect dependency direction or show which dependencies are unrelated.
The analyzer report predates at least the settings refactor and was not rerun.

## 3. Findings by Severity

### Critical

None substantiated in the requested scope.

### High

None substantiated in the requested scope.

### Medium

None substantiated in the requested scope.

### Low

#### L1: Color normalization is duplicated

- **Location:** `src/penroseparquetry/ui/settings.py:27` and
  `src/penroseparquetry/layout.py:35`.
- **Reachability:** Live during dashboard parsing and serialization.
- **Evidence:** Both strip whitespace and leading `#`, validate six hex digits,
  and return uppercase with `#`. The core helper also checks input type.
- **Problem and consequence:** Future changes to the common color contract
  must be kept synchronized; no current user-visible divergence is established.
- **Blast radius:** UI text and border parsing and serialization use the UI
  helper (`ui/settings.py:42`, `ui/settings.py:69`, `ui/settings.py:100`);
  `DashboardState` uses the core helper (`ui/dashboard.py:52`).
  Other consumers were not exhaustively audited.
- **Recommendation:** Consider reusing the core helper in a separate small
  change, preserving field-specific type errors and invalid-input behavior.
- **Validation:** Exercise valid and invalid tile and border colors through
  dashboard parsing and serialization.

## 4. Architectural Drift and Gap Analysis

| Area | Documented direction | Observed implementation | Status | Recommendation |
| :--- | :--- | :--- | :--- | :--- |
| Dashboard | UI calls shared core (`docs/architecture.md`) | `ui/preview.py:26` calls core layout/rendering | Aligned in inspected path | Preserve dependency direction. |
| Server | Local dashboard endpoint | `ui/server.py:49` handles HTTP and endpoint orchestration | Composition boundary; no violation demonstrated | Consider incremental extraction if the handler grows. |
| Package root | Cohesive UI package | `ui/__init__.py:1` is only a docstring | No root import issue demonstrated | Do not move dependencies based solely on cohesion score. |

## 5. Contract and Invariant Inventory

| Contract | Source | Implementation and guard | Result |
| :--- | :--- | :--- | :--- |
| Dashboard settings validation | `docs/requirements.md` | `ui/settings.py:123`, `ui/dashboard.py:18`; `tests/test_ui_smoke.py` | Focused smoke tests pass; not exhaustive. |
| Shared generation | `docs/architecture.md` | `ui/preview.py:26`, `layout.py:269`; `tests/test_pipeline_parity.py` | Selected P1/P2/P3 examples pass; not proof of mathematical correctness. |
| Three SVGs and naming | `docs/cli_and_config.md` | `tests/test_svg_export_smoke.py` | CLI examples pass for all three families; dashboard saving not exhaustively audited. |

## 6. Stack-Specific Analysis

The UI parser validates input and uses `layout_spec_from_settings`
(`ui/settings.py:123`); `DashboardState` validates and converts copies
(`ui/dashboard.py:18`, `ui/dashboard.py:59`). The server validates output
paths and serializes generation (`ui/server.py:201`, `ui/server.py:211`).
Selected geometry coverage and SVG structure are exercised by the focused
tests; exhaustive geometry safety, error paths, and deterministic byte-for-byte
output were not verified.

## 7. Duplication and Consolidation Report

| Concern | Implementations | Consumers checked | Recommendation |
| :--- | :--- | :--- | :--- |
| Color normalization | `ui/settings.py:27`, `layout.py:35` | `ui/settings.py:42`, `ui/settings.py:69`, `ui/settings.py:100`, `ui/dashboard.py:52` | L1: consider sharing the core helper, retaining UI type-error behavior. |

## 8. Documentation, Instructions, and Tooling Recommendations

No documentation change is required by this assessment. Treat the analyzer
report as a prompt for investigation, not proof that a split is required;
rerun it against current code before comparing its metrics.

## 9. Prioritized, Dependency-Ordered Action Plan

| Order | Action | Condition | Acceptance evidence |
| :--- | :--- | :--- | :--- |
| 1 | Optionally consolidate L1. | When touching related validation. | Focused valid/invalid tile and border color tests preserve behavior. |
| 2 | Optionally extract cohesive endpoint operations from the server. | When a concrete maintenance need justifies it. | Existing routes, responses, security checks, generation locking, and entry point remain unchanged; focused endpoint tests pass. |

Do not split `dashboard`, `settings`, or the package root solely for the
reported counts.

## 10. Preserved Strengths

- `DashboardState` isolates conversions with copies (`ui/dashboard.py:18`,
  `ui/dashboard.py:59`).
- Preview generation calls the shared layout pipeline (`ui/preview.py:26`).
- The server keeps request authorization, output-directory validation, and
  generation locking in the request workflow (`ui/server.py:76`,
  `ui/server.py:201`, `ui/server.py:211`).

## Appendix A — Repo-Specific Deterministic Checks

| # | Check | Result | Evidence / limitation |
| :--- | :--- | :--- | :--- |
| 1 | Input validation for shape dimensions, borders, and color handling | Not verified | Focused tests passed but do not establish all three categories comprehensively. |
| 2 | Deterministic output for fixed inputs | Not verified | Repeated byte-identical output was not checked. |
| 3 | Geometry safety | Not verified | `tests/test_pipeline_parity.py` checks selected coverage, not all validity, filtering, and overlap cases. |
| 4 | SVG artifacts, parseability, and naming | Not verified | CLI checks passed for three families; all dashboard save contracts were not independently verified. |
| 5 | Dashboard delegates to shared core rather than duplicating geometry | Pass | Inspected preview path delegates to `build_layout` in `ui/preview.py:26`. |
