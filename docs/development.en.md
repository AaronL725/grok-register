# Development and testing

[Project home](../README.en.md) · [简体中文](development.md)

## Where to start reading

| Change | Entry points and invariants |
| --- | --- |
| Configuration | [app_config.py](../app_config.py) separates structural checks from run requirements. Keep templates and UI fields in sync |
| Interfaces | [GUI and CLI](../grok_register_ttk.py) and the [web API](../web/server.py) share the task engine. [App.tsx](../frontend/src/app/App.tsx) coordinates UI state |
| Browser and tasks | [Flow](../registration_flow.py) determines stages and outcomes. [Parallel coordination](../registration_parallel.py) manages workers. Preserve diagnostics for uncertain submissions |
| Data | [Persistence](../storage/account_service.py) commits SQLite before TXT export. [Legacy import](../storage/legacy_import.py) handles older files. See [database.py](../storage/database.py) for migrations |
| Access | [Sessions](../web/auth.py) work together with [request checks](../web/server.py). Update [frontend types](../frontend/src/lib/api.ts) when changing endpoints |

## Before submitting a change

From the repository root in an active Python virtual environment, run:

```bash
python -m pip install -r requirements-web.txt pytest
python -m pytest -q tests/test_documentation_contracts.py
python -m pytest -q
```

[CI](../.github/workflows/tests.yml) covers Python 3.9 and 3.13, frontend builds, cross-browser checks and Docker. Headless Linux GUI layout tests use Xvfb. See [frontend development](../frontend/README.md) for npm commands. Use isolated test data and check diffs for credentials, personal data and screenshots.

## CLI conventions

`cli`, `--cli` and `start` all enter interactive mode. The prompt still requires `start` to run a task. Use `check` or `health-check` for diagnostics. See [Results](results.en.md) for the scope of pending recovery.
