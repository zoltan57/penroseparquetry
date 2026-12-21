---
name: python-code-reviewer
description: Perform an evidence-based architecture and code review for this Python Penrose parquetry generator project.
---

# Python Code Reviewer

Review this repository with concrete, file-based evidence and practical recommendations.

## When to Use

- Reviewing architecture, correctness, and maintainability.
- Auditing geometry generation, CLI/config contracts, and SVG output flows.
- Evaluating the existing dashboard's layering and readiness for future UI work.

## Technical Scope

- Python 3.12+
- `shapely` geometry operations
- CLI/config handling (`src/penroseparquetry/cli.py`, `config.py`, `settings.py`,
  `pyproject.toml`, and explicit TOML presets under `presets/*.cfg`)
- Core generation, dashboard, and SVG writing modules under `src/penroseparquetry/`
- Package entry points under `src/penroseparquetry/`

If the checkout does not contain these paths or uses a different package layout,
discover the active source roots, entry points, and configuration files instead.
Record that scope in the report; do not treat a different layout as a blocker.

## Review Workflow

1. Map repository layout, entry points, and dependency manifests.
2. Read active `.github/instructions/*.instructions.md` files first.
3. Inspect representative core modules and runner scripts.
4. Compare implementation with `README.md`, `docs/index.md`,
   `docs/requirements.md`, `docs/architecture.md`, and contract docs relevant
   to the review scope. If an expected document is absent, record it as
   not found/unverified; do not block the review or infer its contents.
5. Run available verification commands and report exact outcomes.
6. Produce findings with concrete path/line evidence and clear fix recommendations.
7. Validate recommendations against all affected call sites before finalizing.

## Review Report Template

Before drafting a report, read
[references/review-template.md](references/review-template.md) and use its section
structure and severity/reachability rubric. The template adapts the
architecture/code review format to this repository; do not depend on templates
or reports in other checkouts. Use Section 0 as the verification preface,
Sections 1–10 as the review sections, and Appendix A for required checks.
Appendix B is conditional. Mark a section not applicable only when the review
scope genuinely excludes it; missing docs or behavior that contradicts a
contract are not N/A.

## Deterministic Checks

Always include each required check in Appendix A as **Pass**, **Fail**, or
**Not verified**. Do not report a check as passing when it was not performed.
Assess:

1. Input validation for shape dimensions, borders, and color handling.
2. Deterministic output behavior for fixed inputs.
3. Geometry safety (`Polygon` validity handling and empty/intersection filtering).
4. Output contract consistency (expected SVG outputs and naming).
5. Layering readiness for planned UI work (UI should call core logic, not duplicate it).

## Output Report

Write reports to:

- `docs/reviews/<YYYY-MM-DD>-code-review.md`

Use Section 0 plus the ten numbered sections and required checks in the linked
review template.
Group findings by severity; every finding must include concrete file/line
evidence, reachability, impact, blast radius, and a practical recommendation.
