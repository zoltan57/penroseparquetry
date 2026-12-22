# Architecture & Code Review Report

**Repository target:** Project-wide review of `C:\Github\penroseparquetry`, at
commit `6681c4e`, including the Python package, dashboard assets, tests, and
documented contracts.

**Stack:** Python 3.12.8; Shapely 2.2.0; Pydantic 2.14.4; local HTTP dashboard.
The project declares Python >=3.12 in `pyproject.toml:1-18`.

**Review date:** 2026-12-21

**Baseline:** `README.md`, `docs/index.md`, `docs/requirements.md`,
`docs/architecture.md`, `docs/cli_and_config.md`, and the explicitly proposed
`docs/pattern_generator_contract.md`. The active `.github/instructions/` files
and review template were also consulted. No baseline document was missing.

## 0. Verification Commands and Outcomes

| Command or probe | Outcome |
| :--- | :--- |
| `$env:PYTHONDONTWRITEBYTECODE='1'; .\.venv\Scripts\python.exe -m unittest discover -s tests -v` | **Pass:** 90 tests, 72.573 seconds, exit 0. The installed virtual environment was used without resynchronizing dependencies. |
| `.venv\Scripts\python.exe -` with `ast.parse` over `src/**/*.py` | **Pass:** 16 Python source files parsed; no bytecode generated. |
| In-memory `create_layout_spec` / `build_layout` / `render_tiles_bleed_svg` viewport probe, P1/P2/P3 | **Fail:** for a 120 x 100 mm rectangle, 10 mm bleed, minimum edge 25 mm and two generations, 18/28 P1, 14/19 P2 and 20/46 P3 selected tile bounds exceeded the SVG viewport. See HIGH-01. |
| Repeated in-memory layout and all three SVG renders with the same P1/P2/P3 inputs | **Pass:** tile counts and each SVG string matched in the tested process and environment. This is not a cross-version or exhaustive determinism proof. |
| CLI non-finite rectangle-width probes in a temporary directory | **Fail:** `--shape rectangle --width nan --height 100 --bleed 0` exited 1 with an uncaught `GEOSException` traceback. See MED-02. |
| CLI and dashboard save failure probes in temporary directories, with the second destination blocked by a directory | **Fail:** each replaced an existing first SVG before failing; the third SVG was not created. The CLI exposed a traceback. See MED-01. |

The existing suite passed; the findings below are defects not detected by that
suite. No source or test files were modified. Browser interaction, cross-platform
rendering, and exhaustive mathematical correctness were not independently
verified.

## 1. Executive Summary

- **Verdict:** Needs remediation before relying on the cutting SVGs without
  checking them.
- **Highest impact:** HIGH-01: ordinary straight-edge cutting SVG viewports can
  exclude substantial portions of selected tiles in every family.
- **Other findings:** MED-01: a failed three-file save can replace only part of
  an existing set. MED-02: non-finite dimensions are not consistently rejected
  at the core boundary, and a CLI case exposes a geometry traceback.
- **Strengths:** Family-specific generation, shared coverage checks, and
  reusable rendering have substantial passing tests.
- **Confidence limits:** Findings were reproduced locally on Windows with the
  listed versions. Finite geometry tests do not establish global tiling
  correctness or fabrication suitability.

## 2. Executive Architecture Assessment

The overall direction is coherent: defaults and settings feed a `LayoutSpec`;
layout selects a family generator, filters tiles, and renders SVGs; the CLI and
dashboard call those shared services (`docs/architecture.md:5-42`,
`src/penroseparquetry/cli.py:278-300`, `src/penroseparquetry/ui/preview.py:26-30`).
P2/P3 share a workflow while retaining separate decomposition rules; P1 keeps
its own assessment (`src/penroseparquetry/penrose_workflow.py:73-113`,
`src/penroseparquetry/p1_tiling.py:281-345`).

The highest risk lies between valid in-memory geometry and the exported cutting
artifact: viewport construction does not use all selected straight tile bounds.
Output persistence and dimension validation also differ across boundaries.
The common future generator interface in `docs/pattern_generator_contract.md`
is a proposal, not an implemented API.

## 3. Findings by Severity

### Critical

None substantiated.

### High

#### [HIGH-01] Straight-edge tiles extend outside the cutting SVG viewport

- **Location:** `src/penroseparquetry/layout.py:164-185,337-365`;
  `docs/cli_and_config.md:118-122,172-175`.
- **Reachability:** Live for ordinary straight-profile designs, including
  examples in all three families.
- **Evidence:** Tile selection retains whole polygons that intersect the bleed
  region. The tiles SVG starts with `bleed_zone.bounds` and expands bounds to
  include whole tiles only when a profile is selected. For the common rectangle
  probe in section 0, the viewport in layout coordinates was
  `(-80, -70, 80, 70)` mm; P3 had 20 of 46 selected tile bounds outside it.
  For example, one tile extended to approximately x=99.07 mm.
- **Problem and consequence:** Tile path data exists, but portions outside the
  root SVG viewport can be clipped by SVG consumers, so a cutting view/export
  may omit parts of the whole boundary tiles. This undermines the documented
  whole-tile output and can produce incomplete cutting patterns. Behavior can
  depend on the importing renderer; no particular CAD importer was tested.
- **Blast radius:** Shared `render_tiles_bleed_svg` feeds the CLI writer
  (`layout.py:369-372`, `cli.py:298-300`) and dashboard preview/save
  (`ui/server.py:145-149,165-177`). The combined preview intentionally clips
  to the field and has a different contract. Existing SVG tests check structure
  and renderer/writer agreement (`tests/test_cli_characterization.py:40-77`,
  `tests/test_layout_characterization.py:346-372`), not containment of straight
  tile bounds in the viewport.
- **Recommendation:** Compute the tiles SVG viewport from the union of the
  bleed-zone bounds and **all** selected tile bounds for straight and profiled
  output, retaining the current coordinate inversion and padding semantics.
  Update any affected output documentation and viewport expectations.
- **Validation:** Add focused tests for P1/P2/P3 and straight/profiled styles
  that compare every selected tile bound with the emitted viewBox in layout
  coordinates, plus a representative SVG consumer smoke check if available.

### Medium

#### [MED-01] A failed three-file save can replace only part of an existing set

- **Location:** `src/penroseparquetry/cli.py:291-300`;
  `src/penroseparquetry/ui/server.py:165-177`;
  `src/penroseparquetry/layout.py:331-335,369-372,424-427`.
- **Reachability:** Conditional on a write failure after at least one output
  has been replaced, such as a blocked second destination or a full disk.
- **Evidence:** In isolated temporary directories, both CLI and dashboard save
  replaced an existing `demo_borders.svg` and then failed when
  `demo_tiles_bleed.svg` was a directory; the preview file did not exist.
  The CLI also emitted a traceback because directory creation and writes occur
  outside its exception handler. The UI catches `OSError` at the HTTP boundary
  (`ui/server.py:112-116`), but does not restore already-written outputs.
- **Problem and consequence:** A failed operation can leave old and new designs
  mixed under the same prefix and destroy a prior file. A user must not assume
  that a failed save left the previous three-file set intact.
- **Blast radius:** Both user-facing save paths write sequentially. The
  individual writer test at `tests/test_layout_characterization.py:400-416`
  checks preservation if rendering fails before an individual file is opened;
  it does not cover a later write failure in a three-file save.
- **Recommendation:** Render all three outputs before publication, stage them
  safely in the destination, and define an explicit replacement/rollback
  strategy for failures during publication. Surface CLI filesystem failures as
  concise processing errors without exposing raw local paths. Document any
  remaining inability to guarantee atomicity across three files.
- **Validation:** For both CLI and dashboard, inject failures during staging
  and each publication step with pre-existing sentinel files; assert the
  documented recovery behavior and a clear failure response.

#### [MED-02] Core shape validation lets non-finite dimensions reach Shapely

- **Location:** `src/penroseparquetry/settings.py:26-28,252-264`;
  `src/penroseparquetry/layout.py:111-121,130-135,240-249`;
  `src/penroseparquetry/cli.py:278-289`.
- **Reachability:** Conditional on a Python/API or CLI caller providing a
  non-finite dimension. The dashboard separately rejects non-finite width and
  height (`ui/dashboard.py:36-41`).
- **Evidence:** `make_outer_shape` checks only `<= 0`; NaN is not caught by
  that comparison. `create_layout_spec` accepts it, and building a rectangle
  with NaN width and zero bleed raises Shapely `GEOSException`. The equivalent
  CLI command in section 0 exits 1 with a traceback rather than a concise
  validation error. Some other shape/bleed combinations fail later with a
  different error.
- **Problem and consequence:** Invalid inputs cross the geometry boundary and
  produce inconsistent, non-actionable failures, contrary to the documented
  validation contract and core error guidance.
- **Blast radius:** `build_layout` is exported to Python callers
  (`src/penroseparquetry/__init__.py:1-29`) and is used by the CLI and
  dashboard. The dashboard's separate validation protects its preview path,
  but direct callers and CLI do not use that boundary. Existing non-finite
  shape tests target `DashboardState` (`tests/test_dashboard_preview.py:62-72`);
  CLI non-finite coverage targets bleed (`tests/test_cli_characterization.py:273-288`).
- **Recommendation:** Validate finite positive dimensions in the shared core
  shape boundary before invoking Shapely. Also validate border thicknesses as
  finite and non-negative at the shared boundary, aligning it with the existing
  dashboard validation. Preserve actionable `ValueError` messages.
- **Validation:** Exercise NaN and both infinities for dimensions and border
  thickness via the Python API and CLI, including zero bleed; assert concise
  errors and no SVG output.

### Low

None substantiated.

## 4. Architectural Drift and Gap Analysis

| Area | Documented direction | Observed state | Status | Resolution |
| :--- | :--- | :--- | :--- | :--- |
| Cutting SVG | Whole boundary tiles are included (`docs/cli_and_config.md:118-122`). | Straight viewport is based on bleed bounds, not all selected tiles (`layout.py:342-350`). | **Drift: HIGH-01** | Expand straight and profiled viewports consistently. |
| Validation | Invalid inputs should receive actionable errors (`docs/requirements.md:26-28`; `.github/instructions/error-handling.instructions.md`). | Core dimensions can reach Shapely non-finite; dashboard validation is stricter. | **Gap: MED-02** | Validate at the shared geometry boundary. |
| Dashboard layering | UI calls shared core (`docs/architecture.md:57-61`). | `render_preview` uses `build_layout` and the shared renderer (`ui/preview.py:26-30`). | Aligned in reviewed paths | Preserve this boundary. |
| Future generator API | Explicitly proposed (`docs/pattern_generator_contract.md:1-5`). | Family-specific generators remain in use. | Aligned | Continue treating the proposal as future work. |

## 5. Contract and Invariant Inventory

| Contract | Source | Implementation / guard | Result |
| :--- | :--- | :--- | :--- |
| Shape/border/color validation | `docs/cli_and_config.md:14-36` | Core `layout.py:34-45,111-147`; dashboard `ui/dashboard.py:36-55`; tests `test_dashboard_preview.py:62-72` | **Partial:** MED-02; selected dashboard cases pass. |
| Repeatable output | `docs/requirements.md:22-25` | Three-family repeated in-memory probe, section 0 | **Pass for sampled inputs:** no cross-version guarantee established. |
| Valid geometry, coverage and overlap | `docs/architecture.md:44-49`; family contract in `docs/cli_and_config.md` | `penrose_workflow.py:45-55,94-113`; tests `test_layout_characterization.py:62-77`, `test_p1_tiling.py:212-225`, `test_p2_tiling.py:60-72`, `test_p3_tiling.py:235-248` | **Pass for tested cases**, not a mathematical proof. |
| Three named, parseable SVGs | `docs/requirements.md:15-19` | `cli.py:294-300`; `test_cli_characterization.py:40-77`; dashboard `test_ui_server.py:97-131` | **Partial:** naming/XML tests pass, but HIGH-01 and MED-01 affect usable and failure-path output. |
| UI/core separation | `docs/architecture.md:57-61` | `ui/preview.py:26-30`, `ui/server.py:145-173` | **Pass for inspected paths.** |

## 6. Stack-Specific Analysis

- **Geometry:** Shared coverage rejects invalid/empty polygons and overlap
  (`penrose_workflow.py:45-55`); selected tiles are filtered for intersection
  (`layout.py:173-185`). Tests cover both seeds, profiles, rotations, matching,
  coverage and overlap for representative inputs. Those checks do not prove
  global extendability.
- **Settings and CLI:** Typed nested settings reject unknown fields
  (`settings.py:16-120`), with Python API adaptation at `settings.py:243-314`.
  The active CLI passes no preset (`cli.py:279`); it does not expose a preset
  argument. MED-02 concerns validation after model conversion.
- **SVG and filesystem:** Renderers are shared across presentation paths; file
  naming and parseability are covered, but viewport and multi-file publication
  behavior require HIGH-01 and MED-01.
- **Dashboard:** Server-side parsing and `DashboardState` provide validation;
  preview calls core generation. Tests exercise HTTP preview, conversion and
  saving (`tests/test_ui_server.py:79-158`). The JavaScript was inspected, but
  no browser-based interaction test was run.

## 7. Duplication and Consolidation Report

| Concern | Implementations / consumers | Evidence and recommendation |
| :--- | :--- | :--- |
| Dimension and border validation | Core `layout.py:111-147`; dashboard `ui/dashboard.py:36-55`; CLI and Python API call core. | Dashboard checks finiteness while core does not. Consolidate the invariant at the shared boundary while preserving dashboard-specific messages as needed (MED-02). |
| Three-file SVG publication | CLI `cli.py:291-300`; dashboard `ui/server.py:165-177`. | Both publish sequentially, with differing error handling. Consider a shared, well-defined publication helper after deciding rollback semantics (MED-01); preserve each boundary's error presentation. |

Other reviewed family-specific decomposition code is not recommended for
consolidation merely because it has similar structure: its matching and
geometry rules differ.

## 8. Documentation, Instructions, and Tooling Recommendations

| File / rule | Observation | Recommendation |
| :--- | :--- | :--- |
| `docs/cli_and_config.md:118-122,172-175` | Whole-tile/output wording and straight viewport behavior diverge (HIGH-01). | Correct the implementation; then state viewport behavior for both straight and profiled output. |
| `docs/requirements.md:22-25` | Determinism is a requirement, but the reviewed suite does not directly compare repeated full SVG renders from independently generated identical layouts. | Add focused repeatability regression tests; preserve the distinction between repeatability and mathematical correctness. |
| `.github/instructions/documentation-sync.instructions.md:12-14` | Refers to `parquetry.cfg`, while the active public entrypoints do not load preset files (`cli.py:279`, `ui/server.py:182-188`). | Refer to current defaults/settings and explicitly supported preset API instead. |
| `docs/reviews/2026-12-21-code-review.md` | The earlier settings-only report's proposed CLI preset-path leak was not reachable through the current CLI, which calls `resolve_settings(None, ...)`. | This full review replaces that report by request; assess any path disclosure at actual supported boundaries rather than assuming a CLI preset path. |

## 9. Prioritized, Dependency-Ordered Action Plan

| Order | Action | Dependency | Acceptance evidence |
| :--- | :--- | :--- | :--- |
| 1 | HIGH-01: include all selected tile bounds in tiles SVG viewport. | None. | P1/P2/P3 straight/profiled viewport-containment tests and representative SVG smoke check. |
| 2 | MED-01: define and implement staged three-file publication and recovery. | Agree on failure/rollback contract first. | Injected staging/publication failures preserve or explicitly report the documented state in both interfaces. |
| 3 | MED-02: enforce finite dimensions and border widths in core. | None. | API and CLI non-finite cases reject inputs without traceback or SVG writes. |
| 4 | Add repeatability regression checks and update the outdated instruction reference. | Independent; update output docs alongside HIGH-01 and MED-01. | Tests compare repeated outputs; documentation matches supported interfaces. |

## 10. Preserved Strengths

- Shared coverage and overlap validation is performed before layout tile
  filtering (`penrose_workflow.py:45-55`, `layout.py:173-185`).
- The suite checks representative family-specific matching and geometric
  properties, not just successful execution (`tests/test_p1_tiling.py:84-103`,
  `tests/test_p2_tiling.py:127-148`, `tests/test_p3_tiling.py:157-183`).
- Dashboard previews reuse the shared `build_layout` and renderer
  (`ui/preview.py:26-30`), and the CLI's SVG naming is characterized
  (`tests/test_cli_characterization.py:40-77`).
- User-facing documentation cautions that finite checks do not certify
  fabrication or global correctness (`docs/design_intent_and_references.md:34-40`).

## Appendix A — Repo-Specific Deterministic Checks

| # | Check | Result | Evidence / limitation |
| :-- | :--- | :--- | :--- |
| 1 | Shape dimensions, borders and colors | **Fail** | MED-02; dashboard validation is stricter than core. Color snapping is exercised in UI and CLI tests, but not exhaustively audited. |
| 2 | Fixed-input deterministic output | **Pass** | Repeated in-memory P1/P2/P3 probe in section 0; limited to sampled inputs and this environment. |
| 3 | Polygon validity, empty/intersection filtering, overlap and coverage | **Pass** | `penrose_workflow.py:45-55`, `layout.py:173-185` and passing representative geometry tests; finite tests are not proof for all inputs. |
| 4 | SVG output, parseability and naming | **Fail** | HIGH-01 and MED-01 despite passing XML/naming tests. |
| 5 | Dashboard delegates to shared core | **Pass** | `ui/preview.py:26-30`, `ui/server.py:145-173`; inspected generation/export paths. |

## Appendix B — Provenance and Evidence Notes

`docs/architecture.md` records that P3 development involved exposure to
third-party source and was not a formal clean-room implementation. This review
did not establish licensing or attribution status. The geometry tests are
finite checks and do not establish global tiling correctness.
