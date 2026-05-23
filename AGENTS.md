# BhaashikMorphologician Agent Notes

## Repository Layout

This repository follows the `src/` layout for Python packaging.

- `pyproject.toml`: build metadata and dependency groups
- `README.md`: user-facing setup and workflow notes
- `src/bhaashik/morph/`: canonical package root
- `tests/`: unit and integration coverage
- `docs/`: project status, classification, and archive guidance
- `scripts/`: command-line wrappers for workflows

## Package Naming

- Use underscores for importable package names only when a longer name cannot be avoided.
- Keep hyphenated names only for distributions and console script labels.
- Prefer `bhaashik.morph` in new code.

## Dependency Handling

- Put shared runtime dependencies in `[project.dependencies]`.
- Put optional workflow-specific dependencies in extras.
- Keep compatibility and migration shims lightweight so sibling Bhaashik projects can reuse the
  package without pulling in unnecessary features.

## Working Rules

- Preserve existing generated outputs unless the task explicitly asks to regenerate them.
- Keep edits focused on the package surface, docs, and tests that the change touches.
- Update the project status and changelog when the supported surface changes.
