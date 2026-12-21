---
name: python-code-reviewer
description: Perform an evidence-based architecture and code review for this Python Penrose parquetry generator project.
---

# Python Code Reviewer

Review this repository with concrete, file-based evidence and practical recommendations.

## When to Use

- Reviewing architecture, correctness, and maintainability.
- Auditing geometry generation, CLI/config contracts, and SVG output flows.
- Evaluating readiness for future UI integration.

## Technical Scope

- Python 3.12+
- `shapely` geometry operations
- CLI/config handling (`src/penroseparquetry/cli.py`, `parquetry.cfg`)
- Core generation and SVG writing modules under `src/penroseparquetry/`
- Package entry points under `src/penroseparquetry/`

## Review Workflow

1. Map repository layout, entry points, and dependency manifests.
2. Read active `.github/instructions/*.instructions.md` files first.
3. Inspect representative core modules and runner scripts.
4. Compare implementation with the documented goals in `README.md`,
   `docs/requirements.md`, and `docs/architecture.md`.
5. Run available verification commands and report exact outcomes.
6. Produce findings with concrete path/line evidence and clear fix recommendations.
7. Validate recommendations against all affected call sites before finalizing.

## Review Report Template

Before drafting a report, read
[references/review-template.md](references/review-template.md) and use its section
structure. The template adapts the architecture/code review format to this
repository; do not depend on templates or reports in other checkouts. Keep
repo-specific deterministic checks in Appendix A, and mark a section
not-applicable only when its scope genuinely does not apply.

## Deterministic Checks

Always include explicit pass/fail checks for:

1. Input validation for shape dimensions, borders, and color handling.
2. Deterministic output behavior for fixed inputs.
3. Geometry safety (`Polygon` validity handling and empty/intersection filtering).
4. Output contract consistency (expected SVG outputs and naming).
5. Layering readiness for planned UI work (UI should call core logic, not duplicate it).

## Output Report

Write reports to:

- `docs/reviews/<YYYY-MM-DD>-code-review.md`

Use the 10 numbered sections and required checks in the linked review template.
Group findings by severity; every finding must include concrete file/line
evidence, reachability, impact, blast radius, and a practical recommendation.
