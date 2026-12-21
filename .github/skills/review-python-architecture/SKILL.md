---
name: review-python-architecture
description: Run an evidence-based architectural code review using the Python Architect Reviewer agent and python-code-reviewer skill.
disable-model-invocation: true
---
# Instructions

Execute a comprehensive, evidence-based code review of the target codebase.

## Target Scope
- **Review Target:** the repository root, unless the invoker names a narrower path; review that path instead.
- **Source Root:** `src/`
- **Docs Root:** `README.md`, `docs/requirements.md`, `docs/architecture.md`,
  and any active `docs/` pages.
- **Focus Areas:** tiling geometry correctness, config/CLI contracts, SVG output behavior, and future UI layering readiness.

## Execution Rules
1. Map repository layout, dependency manifests, and configuration files from the project root before inspecting modules.
2. Read real code modules under `src/` (or the specified target path); cite exact file paths and line ranges for every finding.
3. Validate issues by running available repository checks through `uv` (for example compile checks, test commands if present, and SVG smoke generation).
4. Check for duplication, divergent implementations, and extractable helpers.
5. Format the entire review following the standardized 10-section template defined in the `python-code-reviewer` skill.
6. Write the final report to `./docs/reviews/<YYYY-MM-DD>-code-review.md`, using today's date. This path is defined by the skill; do not write the report anywhere else.