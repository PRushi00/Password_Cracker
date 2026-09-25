# Contributing

## Branching model

- `main` — stable, released code. Tagged releases live here.
- `develop` — integration branch; day-to-day work merges here first.
- `feature/*` — branch off `develop`, open a PR back into `develop`.

Releases merge `develop` → `main` and are tagged on `main`
(see `RELEASE_CHECKLIST.md`).

## Development setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
export AUTHTESTER_ALLOW_ANY=1     # bypass the removable-media guard locally
pytest -q
```

## Before opening a PR

- `ruff check .` is clean.
- `bandit -r core protocols interface results security deployment` reviewed.
- Tests pass; new behavior has tests (unit against a fake connector, and an
  opt-in integration test for a live backend).

## Adding a protocol

Implement `AuthenticationBackend`, keep the wire library behind a connector
(as SMB/SSH do), and register it with `register_backend()`. No core changes.
See `docs/protocol-development.md`.

## Scope & ethics

This is an **authorized** testing tool. Contributions must not add mass-targeting,
detection-evasion, or other features designed for unauthorized use.
