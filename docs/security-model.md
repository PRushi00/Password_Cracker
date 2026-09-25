# Security model

This tool performs authentication attempts you are **authorized** to make. It
includes safeguards, but be clear about what each one is — and is not.

## Authorization

- The authorization gate (`security.require_authorization_confirmation`) forces
  an explicit confirmation before any attempt. It is a **safeguard against
  mistakes, not a substitute for having permission.** Only test systems you own
  or have explicit, written permission to test.

## Credential handling (what is guaranteed)

- A **failed** attempt structurally cannot retain the password it tried
  (`AttemptResult` refuses a secret on any non-success). Failed credentials
  never reach results, logs, or exports.
- A **successful** credential is masked in the terminal always, is redacted
  from logs, and is dropped from the in-memory redactor once the run ends.
- It is written to disk **only** when `output.store_successful_password` is
  explicitly enabled — to a `0600` JSON/`.secret` file.

## Credential storage vs. filesystem (important limit)

`0600` only protects a file on a filesystem that enforces Unix permissions.
**exFAT / FAT / NTFS (typical USB formats) do not** — `chmod` is silently
ignored, so any stored credential is readable by anyone with the media. The
tool **detects this and refuses** to write a credential export on such a
filesystem unless `security.allow_credential_store_on_unsafe_fs` is set.

> For credential storage on removable media, use an **encrypted volume**
> (LUKS/dm-crypt, or VeraCrypt) — not chmod. That is the real control.

### The `allow_credential_store_on_unsafe_fs` override

The refusal is the secure default and does not change. The override is an
explicit, per-config opt-in for authorized-lab use on media you accept is
unprotected:

| `store_successful_password` | filesystem enforces 0600 | `allow_credential_store_on_unsafe_fs` | result |
|:--:|:--:|:--:|:--|
| false | — | — | nothing stored (default) |
| true | yes | any | success credential stored `0600` |
| true | **no** | `false`/missing | **refused** — export stays credential-free |
| true | **no** | `true` | success credential stored (permissions **not** enforced) |

Even with the override, the privacy rules are unchanged: only the single
confirmed credential is written, never a failed attempt or the wordlist, and
the terminal stays masked. Enabling it does not weaken any other default.

To enable for a lab (both flags are required):

```yaml
output:
  store_successful_password: true
security:
  allow_credential_store_on_unsafe_fs: true   # you accept the media is unprotected
```

Prefer an encrypted volume over this override whenever possible.

## Removable-media guard (a guardrail, not a boundary)

`security.require_removable_media` makes the tool run only from an *activated*
removable-media deployment (`deployment.json` + a device whose
`/sys/block/<dev>/removable` is `1`). Its purpose is **operational hygiene** —
preventing the toolkit from accidentally running from, or being copied onto, a
client machine or local disk.

It is **not tamper-proof**: the source is editable Python, so anyone with the
code can remove the check. Do not treat it as a security boundary. Detection is
best-effort and Linux-specific; a dev/CI bypass exists (`AUTHTESTER_ALLOW_ANY=1`).

## Identity separation

- **Project identity** (`pyproject.toml` `project_id`): what the software is;
  identical in every copy and backup.
- **Deployment identity** (`deployment.json`, gitignored): a per-USB
  `deployment_id` marking one activated live copy. A stray copy or backup has
  none, so it will not run until deliberately activated.

## Logging

Per-attempt `FAILURE` is DEBUG (quiet by default); lockout / connection errors
are INFO. The logger carries a redactor and does not propagate to root. No
password is ever logged.
