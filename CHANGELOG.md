# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-09-25

First tagged release. Grew from a BAT/SH prototype into a protocol-agnostic,
authorized credential-testing framework.

### Added
- **Core framework (M1):** data models, streaming wordlist reader, scheduler
  (sequential + concurrent), controller, terminal + JSON/CSV reporting.
- **SMB backend (M2):** impacket behind a connector seam, NT-status → result
  mapping, controlled fake connector, and live-lab integration tests.
- **SSH backend (M2-D):** paramiko behind the same seam. Second protocol added
  with no changes to controller/scheduler/reporter, proving protocol independence.
- **`register_backend()`** developer API — add protocols without touching core.
- **Portable-USB deployment (M3):** dynamic project-root detection, separated
  project vs. deployment identity, removable-media run guard, and
  deploy/backup/restore scripts.
- **Packaging & CI:** `pyproject.toml`, GitHub Actions (ruff, bandit, pip-audit,
  pytest), and full `docs/`.

### Security
- Credential retention is structural: failed attempts cannot hold a password;
  a confirmed credential is masked in the terminal, redacted from logs, and
  cleared from memory after a run.
- Credential export is opt-in and written `0600`; the tool **refuses** to write
  credentials on filesystems that cannot enforce it (exFAT/FAT/NTFS).
- Timeout correctness: a confirmed `SUCCESS` is never downgraded to `TIMEOUT`.
- Operational safety: the run halts on account lockout; the removable-media
  guard restricts execution to activated media (a documented soft control, not
  a tamper-proof boundary).

[0.3.0]: https://github.com/PRushi00/Password_Cracker/releases/tag/v0.3.0
