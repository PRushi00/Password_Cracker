# USB deployment

The toolkit is designed to live and run on removable media. It detects its root
dynamically, so it works from any mount point and survives a move to different
media. Nothing hardcodes the USB path or serial number.

## First deployment

From a working copy (dev checkout or a backup):

```bash
scripts/deploy.sh /run/media/<you>/<LABEL>/auth-tester "my rig"
```

This copies the tree to the target and **activates** it there (writes a fresh
`deployment.json` with a new `deployment_id`). Then run in place:

```bash
cd /run/media/<you>/<LABEL>/auth-tester
python3 main.py ssh --target 10.0.0.5 --username root --wordlist list.txt
```

## Checking status

```bash
python3 -m deployment status
```

Shows project id, filesystem, whether the media is removable, whether it can
enforce `0600`, and the activation state.

## What the guard enforces

With `security.require_removable_media: true` (default), a run refuses unless:

1. the copy is **activated** (`deployment.json`, `active: true`), and
2. the project root is on **removable** media.

A plain copy on local disk (or an un-activated copy) will not run. This is an
operational guardrail, not a tamper-proof control (see `security-model.md`).

## Development bypass

```bash
export AUTHTESTER_ALLOW_ANY=1   # skip the guard when developing/testing
```

## Filesystem note

Most USBs are exFAT/FAT and cannot enforce `0600`. Do **not** store credentials
there in plaintext; the tool refuses by default. Use an encrypted volume for
any credential storage.
