# Configuration

Defaults live in `config/default.yaml`; CLI flags override individual values;
`core/config.py` holds the typed model and built-in fallbacks.

| Key | Default | Meaning |
|-----|---------|---------|
| `protocol` | `smb` | backend to use (`smb`, `ssh`, `mock`) |
| `concurrency` | `1` | in-flight attempts (1 = strictly sequential) |
| `timeouts.connection` | `5` | transport/connect timeout (s) |
| `timeouts.authentication` | `5` | auth-phase timeout (s) |
| `behavior.stop_on_success` | `true` | stop at first success |
| `behavior.show_attempts` | `true` | print per-attempt lines |
| `security.require_authorization_confirmation` | `true` | authorization gate |
| `security.mask_password_terminal` | `true` | terminal always masks (always on) |
| `security.require_removable_media` | `true` | run only from activated removable media |
| `security.allow_credential_store_on_unsafe_fs` | `false` | `false`/missing: refuse credential export on a filesystem that can't enforce 0600. `true`: allow it (authorized-lab opt-in). See [security-model](security-model.md#the-allow_credential_store_on_unsafe_fs-override). |
| `output.json` / `output.csv` | `false` | write exports |
| `output.store_successful_password` | `false` | persist the confirmed credential (opt-in) |

The scheduler deadline is derived (`connection + authentication`) and is a
diagnostic that never downgrades a confirmed `SUCCESS`.
