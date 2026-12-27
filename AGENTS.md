# Codex Development Guide

These instructions apply to the whole repository. Read the relevant source,
tests, and documentation before changing behavior. The more detailed
[Copilot instructions](.github/copilot-instructions.md) describe the project
architecture and feature workflows; [Testing and Development](docs/testing-and-dev.md)
covers the current test suite and known coverage limits.

The canonical project version is `services.shared.__version__`. Keep version
badges and other intentionally versioned documentation synchronized when
releasing; do not add independent version constants to agent guidance.

## Project purpose

LinkedIn SSI Booster is a local-first Python application for grounded content
generation, article curation, and Buffer scheduling. It uses a persona graph,
hybrid retrieval, a deterministic truth gate, Derivative of Truth scoring,
confidence-based routing, and continual learning. It also contains Rei Toei's
creative music pipeline, FLUX art-avatar features, and optional integrations
for PostgreSQL, Piper, Katzilla, and MCP agents.

The persona graph and domain-knowledge files supply claims used in generated
content. Treat them as evidence: do not invent project details, metrics, dates,
or links. Personal files under `data/avatar/` may be gitignored; preserve that
privacy boundary and do not expose `.env` values.

## Code organization and conventions

- Keep CLI argument parsing and dispatch in `main.py` and `cli/`; put subsystem
  logic in the relevant service package.
- Keep external integrations behind their service boundary: Buffer through
  `services/buffer_service.py`, Ollama through `services/ollama_service.py`,
  and Rei/Suno operations through `services/rei_toei/`.
- Use absolute imports from the repository root. Do not add `sys.path`
  manipulation to source files.
- Keep modules focused. Treat 500 lines as the upper bound for Python source;
  split growing service modules into private package modules and preserve
  public imports through `__init__.py` or compatibility wrappers.
- Add parameter and return annotations to new or changed functions where
  practical. Use `pathlib.Path` for filesystem paths, module loggers for
  diagnostics, specific exception types, and fail-fast `ValueError`s for
  invalid configuration.
- `print()` is appropriate for intentional CLI or interactive user output;
  use logging for diagnostics.
- Keep configuration in environment variables loaded through the existing
  configuration paths. Never hardcode secrets or commit `.env`.
- Preserve deterministic behavior in tests. Mock network, model, GPU, and
  filesystem boundaries unless a test explicitly covers an integration.
- Avoid unrelated refactors. Keep code, tests, README, and relevant feature
  documentation in sync when behavior or configuration changes.

## Grounding and content rules

- All personal and project claims must be supported by the loaded persona graph,
  domain knowledge, extracted facts, or supplied article evidence.
- Keep retrieval, truth-gate, Derivative of Truth, confidence, and publishing
  decisions explainable. Do not bypass a gate to make a draft publish.
- Preserve platform constraints at both generation and publishing boundaries.
  Buffer is the final publishing boundary; apply channel limits there as well
  as in prompts.
- Keep tests for generated content offline and avoid making real posts or
  submitting real music during tests.

## Working and verification workflow

- Use the existing `.venv`; do not create another environment unless asked.
- Run commands from the repository root.
- For Python edits, compile changed modules with the project interpreter when
  the task calls for verification:

  ```bash
  source .venv/bin/activate
  python -m py_compile path/to/changed_module.py
  ```

- When testing is requested or needed to verify a behavior change, run focused
  tests first and then the full suite for cross-cutting changes:

  ```bash
  source .venv/bin/activate
  python -m pytest -q tests/test_relevant_module.py
  python -m pytest -q
  ```

- Do not use a bare `pytest` command. Do not run live Buffer tests without
  explicit user direction and credentials intended for that test.
- Report the exact test command and outcome. Do not copy a test count into this
  guide; the count changes as tests are added.
- Update `docs/testing-and-dev.md` when the documented suite results or test
  behavior change. Update README and feature docs when user-facing behavior,
  configuration, or subsystem architecture changes.

## Docker

- Use `bash run.sh --profile core ...` for standard app operations and
  `--profile full` when FLUX is needed.
- Docker overrides `OLLAMA_BASE_URL` to the `ollama` service; keep that behavior
  in Compose.
- Use `--build` when a Docker run must include edits from the current workspace.
- PostgreSQL and other optional integrations should remain optional unless the
  task specifically changes their contract.
