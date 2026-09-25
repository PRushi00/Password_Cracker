"""`python -m deployment` — manage the deployment identity of this copy.

Commands:
  activate   mark this location as an active deployment (fresh deployment_id)
  status     show project + deployment identity and media assessment
  deactivate remove the active deployment marker
"""

from __future__ import annotations

import argparse
import sys

from deployment import guard, identity, media
from deployment.paths import find_project_root


def _status() -> int:
    root = find_project_root()
    proj = identity.load_project_identity(root)
    dep = identity.load_deployment(root)
    removable, reason = media.is_removable(root)
    perms_ok = media.preserves_unix_perms(root)

    print(f"project root   : {root}")
    print(f"project        : {proj.get('name')} {proj.get('version')}")
    print(f"project_id     : {proj.get('project_id')}")
    print(f"filesystem     : {media.fstype(root)}")
    print(f"removable media: {removable} ({reason})")
    print(f"enforces 0600  : {perms_ok}")
    if dep:
        print(f"deployment_id  : {dep.get('deployment_id')}")
        print(f"active         : {dep.get('active')}")
        print(f"activated_at   : {dep.get('activated_at')}")
    else:
        print("deployment     : NOT ACTIVATED (this copy will refuse to run)")
    if guard.dev_bypass_active():
        print(f"note           : {guard.BYPASS_ENV}=1 bypass is active")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="deployment")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    act = sub.add_parser("activate")
    act.add_argument("--note", default="", help="free-text note for this deployment")
    sub.add_parser("deactivate")

    args = parser.parse_args(argv)
    if args.command == "status":
        return _status()
    if args.command == "activate":
        root = find_project_root()
        removable, reason = media.is_removable(root)
        if not removable:
            print(f"warning: {reason} — activating anyway, but the run guard "
                  "will refuse unless require_removable_media is disabled.",
                  file=sys.stderr)
        rec = identity.activate(root, note=args.note)
        print(f"activated deployment {rec['deployment_id']} at {root}")
        return 0
    if args.command == "deactivate":
        identity.deactivate()
        print("deactivated")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
