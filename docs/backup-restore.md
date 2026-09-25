# Backup & restore

The whole project is a plain directory tree, so it backs up and restores by
copying. Identity is separated so that copies are inert until activated:

- A **backup** carries the project identity but **no active deployment**
  (`deployment.json` is excluded), so it cannot run on its own.
- A **restore** copies a backup to a replacement USB and **activates** it there
  with a fresh `deployment_id`.

## Back up

```bash
scripts/backup.sh /path/to/backups/auth-tester-$(date +%F)
```

Produces an inert, restorable copy (excludes `.venv`, caches, `deployment.json`,
result/secret files — see `scripts/_excludes.txt`).

## Restore to a replacement USB

```bash
scripts/restore.sh /path/to/backups/auth-tester-2026-09-25 \
                   /run/media/<you>/<NEWLABEL>/auth-tester "replacement rig"
```

This copies the backup to the new media and activates it (new `deployment_id`,
`active: true`), after which it runs in place.

## Notes

- Backups are safe to keep on local disk or cloud (they are inert and, by
  default, contain no stored credentials).
- If you enabled credential storage, exclude/scrub `*.secret` and any
  `results.*` before backing up, and prefer an encrypted volume. `_excludes.txt`
  already omits them.
