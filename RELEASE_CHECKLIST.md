# Release checklist

Run through this before tagging every release.

- [ ] **Tests pass** — `pytest -q` (unit) and, with labs up, `pytest -q -m integration`.
- [ ] **Security audit** — `bandit -r core protocols interface results security deployment` and `pip-audit`; review findings.
- [ ] **README updated** — features, usage, and status reflect the release.
- [ ] **Changelog updated** — a dated `## [x.y.z]` section in `CHANGELOG.md`.
- [ ] **Version bumped** — `pyproject.toml` `[project].version` matches the tag.
- [ ] **Git tag created** — annotated `vX.Y.Z` on `main` after merging `develop`.

## Cutting the release

```bash
# 1. finish work on develop; verify the checklist above
git checkout main
git merge --no-ff develop -m "release: vX.Y.Z"
git tag -a vX.Y.Z -m "auth-tester vX.Y.Z"
git push origin main develop --tags
```

Versioning follows SemVer: PATCH for fixes, MINOR for backward-compatible
features (e.g. a new protocol backend), MAJOR for breaking changes.
