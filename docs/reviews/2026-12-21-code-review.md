# Code Review — `src/penroseparquetry/settings.py`

## 1) Review scope

- Primary file reviewed: `src/penroseparquetry/settings.py`
- Related call sites and contracts reviewed:
  - `src/penroseparquetry/cli.py`
  - `src/penroseparquetry/ui/settings.py`
  - `src/penroseparquetry/ui/server.py`
  - `src/penroseparquetry/layout.py`
  - `src/penroseparquetry/penrose_workflow.py`
  - `tests/test_config.py`
  - `tests/test_ui_server.py`
  - `tests/test_cli_characterization.py`
  - `tests/test_layout_characterization.py`

## 2) Repository layout and entry points

- Dependency manifest and runtime floor:
  - `pyproject.toml:1-18` (`requires-python >=3.12`, `pydantic`, `shapely`, script entry points)
- Package entry points:
  - `pyproject.toml:16-18`
  - `src/penroseparquetry/cli.py:274-319`
  - `src/penroseparquetry/ui/server.py:182-206`
- Settings flow:
  - typed settings + preset loading: `src/penroseparquetry/settings.py:16-364`
  - CLI consumes shared settings: `src/penroseparquetry/cli.py:279-286`
  - UI consumes shared settings: `src/penroseparquetry/ui/settings.py:37-41`, `src/penroseparquetry/ui/server.py:140-168`

## 3) Instructions and goal alignment

- Reviewed active instructions before analysis:
  - `.github/instructions/documentation-sync.instructions.md`
  - `.github/instructions/error-handling.instructions.md`
  - `.github/instructions/services.instructions.md`
- `Penrose Project.md` was not found in the repository. Goal comparison was performed against:
  - `docs/requirements.md`
  - `docs/architecture.md`
- `settings.py` aligns with current architecture goals by centralizing typed config and feeding both CLI/UI through common adapters (`layout_spec_from_settings`, `resolve_settings`).

## 4) Deterministic checks (required)

1. **Input validation for shape dimensions, borders, and color handling — PASS**
   - Shape/border/bleed constraints enforced in core: `src/penroseparquetry/layout.py:111-127`, `130-147`.
   - Settings typing and strict unknown-field rejection: `src/penroseparquetry/settings.py:16-120`.
   - Tests: `tests/test_dashboard_preview.py:62-72`, `tests/test_ui_server.py:160-176`, `tests/test_config.py:49-71`.

2. **Deterministic output behavior for fixed inputs — PASS**
   - Rendered SVGs match persisted writer output byte-for-byte: `tests/test_layout_characterization.py:346-373`.
   - UI save path writes exactly returned SVG payloads: `tests/test_ui_server.py:127-131`.

3. **Geometry safety (`Polygon` validity and empty/intersection filtering) — PASS**
   - Invalid/empty polygon guardrails: `src/penroseparquetry/penrose_workflow.py:45-55`.
   - Tile filtering for empty/non-intersecting polygons: `src/penroseparquetry/layout.py:173-186`.

4. **Output contract consistency (SVG outputs and naming) — PASS**
   - CLI writes three expected artifacts (`_borders`, `_tiles_bleed`, `_combined_preview`): `src/penroseparquetry/cli.py:294-305`.
   - Contract characterization tests: `tests/test_cli_characterization.py:40-77`, `81-99`.

5. **Layering readiness for planned UI work — PASS**
   - UI path delegates to shared settings/layout code, not duplicate geometry:
     - `src/penroseparquetry/ui/settings.py:37-41`, `68-115`
     - `src/penroseparquetry/ui/server.py:140-173`

## 5) Findings by severity

### Low

#### L-1: Potential absolute-path disclosure in user-visible errors

- Evidence:
  - `src/penroseparquetry/settings.py:185-187` raises `FileNotFoundError(f"Preset file not found: {preset_path}")`.
  - CLI reports caught message directly: `src/penroseparquetry/cli.py:288-289`.
- Why it matters:
  - Error-handling guidance asks user-facing messages to avoid local absolute filesystem paths.
- Recommendation:
  - Return basename-only in user-facing exceptions (e.g., `{preset_path.name}`) and keep full path only in debug logs where needed.
- Blast radius checked:
  - Callers: `load_preset`/`resolve_settings` in `src/penroseparquetry/settings.py:208-235`;
  - UI path uses same resolver via `src/penroseparquetry/ui/settings.py:37-39`.

## 6) Strengths observed

- Strong schema boundaries (`extra="forbid"`) across nested settings models: `src/penroseparquetry/settings.py:16-120`.
- Shared conversion path from validated settings to `LayoutSpec` reduces drift between CLI/UI/API: `src/penroseparquetry/settings.py:252-314`.
- Filename macro expansion includes explicit invalid-character blocking and malformed-macro detection: `src/penroseparquetry/settings.py:344-351`.

## 7) Consumer and blast-radius validation

- `layout_spec_from_settings` consumers validated:
  - CLI: `src/penroseparquetry/cli.py:280`
  - UI settings bootstrap/parser: `src/penroseparquetry/ui/settings.py:39`, `113`
  - UI server defaults: `src/penroseparquetry/ui/server.py:41`
- Prefix resolution consumers validated:
  - UI export/save: `src/penroseparquetry/ui/server.py:160`, `167`
  - CLI save prefix: `src/penroseparquetry/cli.py:282-286`

## 8) Verification commands and exact outcomes

1. `uv run pytest tests/test_config.py tests/test_ui_server.py::DashboardServerTests::test_preview_conversion_and_explicit_saves tests/test_layout_characterization.py::LayoutCharacterizationTests::test_svg_renderers_match_file_exports tests/test_cli_characterization.py::CliCharacterizationTests::test_cli_override_writes_three_parseable_svgs`
   - **Failed**: locked executable during `uv` environment handling (`penroseparquetry-ui.exe` in use; OS error 32).

2. `C:\Github\penroseparquetry\.venv\Scripts\python.exe -m pytest ...`
   - **Failed**: `No module named pytest`.

3. `PYTHONPATH=C:\Github\penroseparquetry\tests;C:\Github\penroseparquetry\src C:\Github\penroseparquetry\.venv\Scripts\python.exe -m unittest tests.test_config tests.test_ui_server.DashboardServerTests.test_preview_conversion_and_explicit_saves tests.test_layout_characterization.LayoutCharacterizationTests.test_svg_renderers_match_file_exports tests.test_cli_characterization.CliCharacterizationTests.test_cli_override_writes_three_parseable_svgs`
   - **Passed**: `Ran 12 tests in 1.012s, OK`.

## 9) Recommended follow-up order

1. Address L-1 path disclosure in `settings.py` and ensure user-facing surfaces preserve safe wording.
2. Add/adjust a regression test that asserts missing-preset errors do not include absolute paths when surfaced through CLI/UI boundaries.

## 10) Overall assessment

- `settings.py` is architecturally sound, strongly typed, and correctly positioned as a shared config boundary for CLI/UI/core layout.
- Deterministic and contract checks reviewed here are currently passing.
- One low-severity hardening item remains around user-facing path disclosure.
