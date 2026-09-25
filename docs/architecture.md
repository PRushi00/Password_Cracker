# Architecture

```
main.py / interface.cli
        │  (deployment guard: run only from activated removable media)
        ▼
Authorization gate ── security/authorization.py
        ▼
Controller ─────────── core/controller.py   (owns the run lifecycle + safety invariants)
        ▼
Scheduler ──────────── core/scheduler.py     (sequential or concurrent; stop-on-success/lockout)
        ▼
AuthenticationBackend  protocols/base.py      (protocol-agnostic seam)
   ├── SMBBackend       protocols/smb/         (impacket, behind a connector)
   ├── SSHBackend       protocols/ssh/         (paramiko, behind a connector)
   └── MockBackend      protocols/mock.py      (no network; tests / --dry-run)
        ▼
Result processing ──── core/models.py, results/  (terminal + JSON/CSV, credential-safe)
```

## Principles

- **Protocol independence.** The controller/scheduler/reporter know only
  `AuthenticationBackend.authenticate(target, user, password) -> AttemptStatus`.
  SMB and SSH were both added without changing core — the proof the seam works.
- **Per-protocol shape.** Each `protocols/<name>/` package has: `errors.py`
  (library-agnostic outcome mapping), `client.py` (the connector seam),
  `fake.py` (a controlled test connector), `<lib>_connector.py` (the *only*
  module importing the third-party library), `authenticator.py` (the backend).
- **Credential safety is structural.** A failed `AttemptResult` cannot hold a
  password; a success keeps it behind `reveal_secret()`. See security-model.md.
- **Dynamic root.** `deployment/paths.py` finds the project root at runtime
  (nearest `pyproject.toml`); nothing hardcodes an absolute path or mount point.

See `protocol-development.md` to add a backend, and `security-model.md` for the
threat model and its explicit limits.
