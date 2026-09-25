# auth-tester

A protocol-agnostic **authorized** credential-testing tool. You give it a
target, a username, and a wordlist; it tries each candidate through a pluggable
protocol backend, stops on the first confirmed success, and reports the
attempts and result.

> ⚠️ **Authorized use only.** Only run this against systems you own or have
> explicit, written permission to test. Unauthorized authentication attempts
> may be illegal. The tool enforces an authorization confirmation gate by
> default; that gate is a safeguard, not a substitute for actually having
> permission.

## Status

**Milestone 1 — done.** Full skeleton: data models, protocol interface,
streaming wordlist engine, scheduler (sequential + concurrent), terminal
reporting, JSON/CSV export, the authorization gate, and credential-safe result
handling. A `mock` backend and `--dry-run` exercise the entire pipeline with
**no network activity**.

**Milestone 2-A — done.** SMB backend structure, library-agnostic:
* NT-status → result mapping in `protocols/smb/errors.py` (incl. lockout and
  "password valid but administratively blocked" codes).
* The `SmbConnector` seam in `protocols/smb/client.py` — the single, narrow
  boundary the SMB library will live behind.
* `SMBBackend` with per-attempt connection lifecycle, the three-layer
  timeout/cancellation design, and exception containment.
* A controlled `FakeSmbConnector` and unit tests covering every outcome plus
  session-cleanup accounting.

**Milestone 2-B — done.** The live SMB backend, using **impacket**:
* `protocols/smb/impacket_connector.py` is the one and only module that imports
  impacket, translating its `SessionError` / socket / NetBIOS exceptions into
  the internal exception vocabulary. It is the whole of the library dependency.
* Integration tests (`tests/integration/test_smb_lab.py`) run against an
  authorized, isolated Samba service and verify SUCCESS / FAILURE /
  CONNECTION_ERROR classification and a full stop-on-success pipeline run —
  proven against a real service, not just asserted in code. They self-skip
  unless the lab env is set and reachable.

**Milestone 2-C — done.** Reliability + hardening + operational safety:
* Timeout correctness — connection / authentication / scheduler-deadline are
  separate, and a confirmed `SUCCESS` is never downgraded to `TIMEOUT`.
* Concurrent cancellation no longer crashes on a cancelled future; `main()` has
  a top-level guard so no unexpected exception dumps a raw traceback.
* Secret export files (`.secret`, and JSON when storage is enabled) are created
  `0600`; the confirmed credential is cleared from the in-memory redactor once
  the run completes; the redactor is attached to the logger with propagation
  off.
* Per-attempt `FAILURE` logging moved to DEBUG; lockout / connection errors stay
  at INFO.
* **Lockout halt:** on `STATUS_ACCOUNT_LOCKED_OUT` the run stops immediately
  (sequential and concurrent, regardless of `stop_on_success`) and reports the
  reason, so a locked account is not pushed further.

**Milestone 2-D — done.** Second protocol: **SSH** (paramiko), added purely as
a new `protocols/ssh/` package + one registry line, with **no change** to the
controller, scheduler, or reporter — confirming the abstraction is genuinely
protocol-independent. Same shape as SMB: `errors.py` (library-agnostic mapping),
`client.py` (`SshConnector` seam), `fake.py` (controlled test connector),
`paramiko_connector.py` (the only module importing paramiko), `authenticator.py`.
Only password auth is attempted (`allow_agent`/`look_for_keys` off) so results
are never contaminated by local SSH keys. Live integration tests run against an
isolated sshd (`scripts/ssh_lab.sh`).

Supported protocols: `smb` (impacket), `ssh` (paramiko), `mock` (dry-run/tests).

**Milestone 3 — in progress.** Professionalization: `pyproject.toml` packaging,
GitHub Actions CI (`.github/workflows/ci.yml`: ruff + bandit + pip-audit +
pytest), full docs under [`docs/`](docs/), and a `register_backend()` developer
API so new protocols need no core changes.

**Portable-toolkit deployment.** The toolkit runs *in place from activated
removable media* and refuses to run from a plain local copy (an opsec guardrail
— see [docs/security-model.md](docs/security-model.md) for its limits). Project
root is detected dynamically; nothing hardcodes a path or USB serial. See
[docs/usb-deployment.md](docs/usb-deployment.md) and
[docs/backup-restore.md](docs/backup-restore.md); manage a deployment with
`python3 -m deployment status|activate`.

### Docs

[architecture](docs/architecture.md) ·
[installation](docs/installation.md) ·
[configuration](docs/configuration.md) ·
[protocol-development](docs/protocol-development.md) ·
[testing](docs/testing.md) ·
[security-model](docs/security-model.md) ·
[usb-deployment](docs/usb-deployment.md) ·
[backup-restore](docs/backup-restore.md)

### Running the integration lab

Rootless-podman helper (isolated Samba, localhost high port, known account):

```bash
scripts/smb_lab.sh start           # starts Samba on 127.0.0.1:4450, user labuser
cp tests/fixtures/lab.env.example tests/fixtures/lab.env
. tests/fixtures/lab.env
python -m pytest -m integration -v  # runs the live SMB tests
scripts/smb_lab.sh stop
```

Real run against that lab:

```bash
python main.py smb --target 127.0.0.1 --smb-port 4450 --username labuser \
  --wordlist list.txt --i-am-authorized
```

> **Lockout:** `STATUS_ACCOUNT_LOCKED_OUT` → `AttemptStatus.LOCKED_OUT` halts
> the run immediately and is reported as the halt reason (M2-C).

## Layout

```
main.py              entry point
config/default.yaml  default operational parameters
core/                models, config, wordlist, scheduler, controller, exceptions
protocols/           backend abstraction + registry (mock now, smb stub)
interface/           CLI, interactive prompts, terminal primitives
results/             terminal reporter, JSON + CSV exporters
security/            authorization gate, secret masking, redacting logger
tests/               unit + integration (mock backend)
```

## Install

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt          # PyYAML (optional), plus pytest for tests
```

`PyYAML` is optional — without it the built-in defaults in `core/config.py`
apply and the tool still runs.

## Usage

Interactive:

```bash
python main.py
```

Non-interactive:

```bash
python main.py smb --target 192.168.56.10 --username admin --wordlist rockyou.txt
python main.py ssh --target 192.168.56.10 --port 2222 --username root --wordlist rockyou.txt
```

Dry-run the whole pipeline with no network (simulate a hit on `admin123`):

```bash
python main.py --dry-run --target 10.0.0.5 --username admin \
  --wordlist list.txt --mock-valid admin123 --i-am-authorized
```

Useful flags: `--concurrency N`, `--connection-timeout`, `--auth-timeout`,
`--json PATH`, `--csv PATH`, `--store-successful-password`, `--no-attempts`,
`--i-am-authorized` (assert authorization non-interactively), `--config PATH`.

Exit codes: `0` success (credential found), `1` no success, `2` error/aborted,
`130` interrupted.

## Configuration

`config/default.yaml` holds the defaults; CLI flags override individual values.
Note `output.store_successful_password: false` — persisting the confirmed
credential is **opt-in**.

## Credential-safety design

This is a core requirement, enforced structurally rather than by convention:

* A **failed** attempt result cannot hold the password it tried — the value is
  never stored on the object, and `AttemptResult` raises if you try to attach a
  secret to a non-success result.
* A **successful** result keeps the credential behind `reveal_secret()`; the
  default string/repr/`to_public_dict()` forms are always masked.
* The **terminal** always shows `********`, regardless of config.
* **JSON/CSV** exports contain only credential-free per-attempt data. The
  confirmed password is written only when `--store-successful-password` is set —
  to a dedicated `<csv>.secret` sidecar for CSV, or a single
  `successful_password` field for JSON.
* The **logger** carries a redacting filter as a backstop.

## Concurrency & stop-on-success

`concurrency: 1` (default) is strictly sequential with exact attempt ordering.
`concurrency > 1` runs up to N attempts at once; on success the scheduler stops
pulling new candidates and cancels not-yet-started work. Attempts already
running are allowed to finish and their late results are discarded — this is a
tested property (`tests/unit/test_scheduler.py`), not an assumption that
parallel execution equals sequential.

## Testing

```bash
python -m pytest -q
```

Covers empty/whitespace candidates, malformed targets, missing wordlists,
duplicate handling, result masking, JSON/CSV serialization, timeout and
connection-failure classification, stop-on-success (sequential and concurrent),
concurrency limits, and an end-to-end mock-backend pipeline.
