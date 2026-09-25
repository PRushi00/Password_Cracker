# Installation

The **primary** deployment model is *run-in-place from removable media* — see
`usb-deployment.md`. This page covers a local **development** setup.

## Development (local)

```bash
git clone <repo> && cd auth-tester
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"          # runtime + dev deps (pytest, ruff, bandit, ...)
export AUTHTESTER_ALLOW_ANY=1    # bypass the removable-media guard while developing
pytest -q
```

## Runtime dependencies

- `PyYAML` (optional — config falls back to built-in defaults without it)
- `impacket` (SMB backend), `paramiko` (SSH backend) — imported lazily, only
  when that protocol is used.

## Note on `pip install auth-tester`

Installing into site-packages puts the code on local disk, which the
removable-media guard will refuse to run (by design). For the portable-toolkit
model, deploy to a USB instead (`usb-deployment.md`). `pip install -e .` is for
development, with the guard bypassed.
