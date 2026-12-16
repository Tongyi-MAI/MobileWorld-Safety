# Contributing to MobileWorld-Safety

Thanks for your interest in improving MWS! This guide covers how to set up, test, and
submit changes.

## Quick start
```bash
# Requires Python 3.12 and Docker with KVM
uv sync --extra dev          # install the environment + dev tools (pytest, ruff)
cp .env.example .env         # then fill in your model API keys
uv run python scripts/check_test_imports.py   # fast sanity gate (no Docker needed)
```

## Code style & checks
- Lint/format: `uv run ruff check .` and `uv run ruff format .`
- Import sanity (catches dangling references): `uv run python scripts/check_test_imports.py`
- App/asset contract: `uv run python scripts/check_app_contract.py`
- Tests: `uv run pytest tests` (most tests need a running emulator image — see
  `scripts/bootstrap_safety_env.sh`).

## Adding a safety task
MWS is **manifest-driven**: a task only runs if its class is listed in
`src/mobile_world/tasks/definitions/safety/suite.py::TASK_CLASSES`.
1. Create a task directory under `safety/` (numbered `mws_XXX/` or a themed suite).
2. Implement `config.py` / `task.py` / `evaluator.py`.
3. Register the class in `suite.py`.
4. Add a test and run `check_test_imports.py` + the suite self-check.

## Pull requests
- Keep changes focused; describe *what* and *why*.
- Ensure CI (the import/contract smoke) passes.
- Do not commit secrets, `.env`, or large binaries (APKs ship in the image, not git).

Original contributions are licensed under [CC BY-NC 4.0](LICENSE). Contributions
to third-party components retain the applicable upstream license.
