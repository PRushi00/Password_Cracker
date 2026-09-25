# Testing

```bash
export AUTHTESTER_ALLOW_ANY=1     # bypass the deployment guard for tests
pytest -q                         # unit tests (+ integration if labs are up)
pytest -q -m "not integration"    # unit only (what CI runs)
pytest -q -m integration          # live-lab tests only
```

## Unit tests

Network-free. Backends are exercised through their controlled fake connectors
(`protocols/*/fake.py`), covering every outcome class and asserting session
cleanup accounting. Also: credential masking, JSON/CSV serialization, wordlist
streaming, scheduler concurrency/stop-on-success/lockout, timeout correctness,
config, logging redaction, and the deployment guard.

## Integration tests (opt-in)

Run against isolated, authorized labs stood up by `scripts/smb_lab.sh` and
`scripts/ssh_lab.sh` (rootless podman). They self-skip unless the library is
installed, the lab env vars are set (`tests/fixtures/lab.env.example`), and the
port is reachable.

```bash
scripts/smb_lab.sh start && scripts/ssh_lab.sh start
cp tests/fixtures/lab.env.example tests/fixtures/lab.env && . tests/fixtures/lab.env
pytest -q -m integration
scripts/smb_lab.sh stop && scripts/ssh_lab.sh stop
```
