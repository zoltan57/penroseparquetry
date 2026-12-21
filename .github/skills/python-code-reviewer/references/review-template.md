# Architecture & Code Review Report Template

Use this template for reviews of this Penrose parquetry repository. It adapts a
review format from another project; its examples and findings are not evidence
about this codebase. Replace bracketed prompts, remove instructional notes, and
retain Section 0 plus Sections 1–10. Section 0 is a verification preface; there
are ten numbered review sections.

---

**Repository Target:** `[repository root or requested scope]`

**Target Stack:** Python `[supported range]` | Shapely `[version/range if relevant]` | `[other relevant dependencies]`

**Review Date:** `[YYYY-MM-DD]`

**Canonical Baseline:** `README.md`, `docs/index.md`, `docs/requirements.md`, `docs/architecture.md`, and contract docs relevant to the review scope

If an expected baseline document is absent, record it as not found/unverified.
Do not block the review or infer the missing document's contents.

---

## 0. Verification Commands and Outcomes

Record commands actually run, with exact outcomes. Include failed, blocked, or
unavailable checks; do not imply a clean baseline when checks were not run.

| Command | Outcome |
| :--- | :--- |
| `[command]` | `[pass/fail/blocked/not run, exact result]` |

State whether any findings are test failures or defects/contract gaps that passed
the available suite.

## 1. Executive Summary

- **Verdict:** `[sound / sound with conditions / needs remediation]`
- **Highest-impact findings:** `[finding IDs and concise consequences]`
- **Important verified strengths:** `[evidence-backed summary]`
- **Confidence limits:** `[unavailable checks, unverified assumptions, or none]`

## 2. Executive Architecture Assessment

Summarize architecture quality and principal risks, grounded in inspected code
and current project docs. Address, where relevant:

- geometry generation and family boundaries;
- settings/configuration flow across Python API, CLI, and dashboard;
- rendering and SVG persistence boundaries;
- UI-to-core dependency direction;
- validation, deterministic behavior, and future-generator readiness.

Distinguish implemented behavior from planned architecture. Do not report a
design proposal as an existing implementation contract.

## 3. Findings by Severity

Group findings under **Critical**, **High**, **Medium**, and **Low**. Write
“None” for a severity with no substantiated findings.

Apply these severity levels consistently:

- **Critical:** A broadly reachable defect risks severe security/privacy impact,
  destructive data loss, or materially corrupted output with no practical
  mitigation.
- **High:** A reachable defect breaks an important supported contract or can
  produce materially incorrect geometry/output for a common supported use.
- **Medium:** A material defect is limited to narrower inputs or has a workable
  mitigation, or a latent risk has a concrete, plausible activation condition.
- **Low:** A limited usability, documentation, or maintainability issue with no
  demonstrated material effect on generated geometry or output.

Reachability describes whether and how the issue can occur:

- **Live:** Reached through an ordinary supported path now.
- **Conditional:** Reached now only when a specific input, configuration, or
  environment condition is met; name that condition.
- **Latent:** Not reached in the current supported workflow, but a specific
  plausible future change would activate it.
- **Not reachable:** The candidate was checked and disproved. Do not list it as
  a confirmed finding; mention it only when documenting resolution of a
  previously raised concern.

Use this format for each finding:

### [SEVERITY-ID] Concise, concrete finding

- **Location:** `[absolute or repository-relative file and exact line(s)]`
- **Reachability:** `[live / latent / conditional / not reachable]`; explain the
  execution or maintenance path and any condition that activates it.
- **Evidence:** `[observed code, test, or documentation behavior]`
- **Problem and consequence:** `[contract violated or concrete risk]`
- **Blast radius:** `[all relevant callers, consumers, exports, tests, and docs
  checked; state “none beyond …” only when verified]`
- **Recommendation:** `[smallest practical fix and any sequencing constraint]`
- **Validation:** `[focused regression test/check that would verify the fix]`

Do not elevate speculative risks. Label a latent risk with the concrete change
that would make it reachable. Avoid duplicating one issue across severities.
Missing evidence is **Not verified**, not a pass. A mismatch between
implementation and a documented contract is drift, not N/A.

## 4. Architectural Drift and Gap Analysis

Compare documented direction with current implementation. Include only material
gaps or useful confirmations.

| Area / component | Documented direction | Observed implementation | Status / severity | Recommended resolution |
| :--- | :--- | :--- | :--- | :--- |
| `[area]` | `[source document and contract]` | `[code evidence]` | `[aligned / drift / gap]` | `[action or none]` |

## 5. Contract and Invariant Inventory

Trace the applicable user-visible and internal contracts to their enforcing
code and tests. Use requirements and docs as the starting point; do not invent
formal invariant identifiers that the project does not define.

| Contract / invariant | Source of truth | Implementation and guard | Result | Gap / recommendation |
| :--- | :--- | :--- | :--- | :--- |
| `[e.g. SVG output naming]` | `[doc path/lines]` | `[code/test path/lines]` | `[pass/fail/partial/not verified]` | `[action or none]` |

Include relevant configuration, geometry, output, and UI-boundary contracts.
Explain when a test is only characterization and does not establish
mathematical correctness.

## 6. Stack-Specific Analysis

Report only areas material to the requested scope. For this project, consider:

- **Geometry:** polygon validity, empty geometries, intersections/overlap,
  coverage, tolerances, and family-specific matching behavior.
- **Settings and CLI:** input types/ranges, defaults, preset/environment
  resolution, validation boundaries, and user-facing errors.
- **SVG and filesystem output:** in-memory rendering, file naming, the
  documented three-output contract, parseability, and failure behavior. If the
  implementation diverges, report contract drift; use N/A only when the
  requested review scope excludes output behavior.
- **Dashboard/UI:** shared core usage, input conversion, preview lifecycle,
  output-path boundaries, and user-safe error handling.

For each included area, cite representative evidence and explain practical
implications. Do not restate every finding; cross-reference its ID.

## 7. Duplication and Consolidation Report

Identify only verified duplication or coupling that has a concrete maintenance
cost. Trace consumers before recommending extraction or consolidation.

| Concern | Existing implementations | Evidence of duplication/coupling | Consumers checked | Recommendation |
| :--- | :--- | :--- | :--- | :--- |
| `[concern]` | `[symbols/files]` | `[specific repeated or divergent behavior]` | `[call sites]` | `[action, or none]` |

If no material duplication is found, say so and name the areas examined.

## 8. Documentation, Instructions, and Tooling Recommendations

Report verified drift in `README.md`, `docs/`, `.github/instructions/`,
`.github/skills/`, or test guidance. Separate corrections required to reflect
current behavior from optional process improvements.

| File / rule | Observed mismatch or missing guard | Evidence | Recommendation |
| :--- | :--- | :--- | :--- |
| `[path and lines]` | `[specific gap]` | `[code/test/contract evidence]` | `[targeted update]` |

Do not recommend broad documentation rewrites without evidence of user or
contributor impact.

## 9. Prioritized, Dependency-Ordered Action Plan

List only actions justified by findings or material contract gaps. Respect
dependencies and identify changes that must precede a future feature.

| Order | Finding / action | Dependency or activation condition | Acceptance evidence |
| :--- | :--- | :--- | :--- |
| 1 | `[ID and concrete action]` | `[prerequisite, or none]` | `[test or observable result]` |

Group actions into phases only when sequencing materially improves safety.

## 10. Preserved Strengths

Record verified practices worth preserving, each with concrete evidence. Focus
on correctness or architecture properties rather than generic praise. If none
are material to the reviewed scope, say so.

## Appendix A — Repo-Specific Deterministic Checks

Always report each check below as **Pass**, **Fail**, or **Not verified**. Cite
the code/tests/docs supporting the result. Do not convert absence of a regression
test into a pass.

| # | Check | Result | Evidence / limitation |
| :-- | :--- | :--- | :--- |
| 1 | Input validation for shape dimensions, borders, and color handling | `[Pass/Fail/Not verified]` | `[evidence]` |
| 2 | Deterministic output for fixed inputs | `[Pass/Fail/Not verified]` | `[evidence]` |
| 3 | Geometry safety: polygon validity, empty filtering, intersections/overlap, and coverage where applicable | `[Pass/Fail/Not verified]` | `[evidence]` |
| 4 | Output contract: expected SVG artifacts, parseability, and filename/naming behavior | `[Pass/Fail/Not verified]` | `[evidence]` |
| 5 | Existing dashboard layering: UI delegates to shared core logic rather than duplicating geometry | `[Pass/Fail/Not verified]` | `[evidence]` |

## Appendix B — Provenance and Evidence Notes (When Applicable)

Use only when source provenance, attribution, mathematical references, or
evidence traceability materially affects the review. State what was verified
and what remains unverified. Do not infer clean-room implementation, licensing
status, or global mathematical correctness from finite tests.
