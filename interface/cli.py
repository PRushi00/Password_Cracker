"""Command-line interface.

Two entry modes:

* ``python main.py``                      -> interactive prompts
* ``python main.py <protocol> --target …`` -> non-interactive

Both funnel through the same authorization gate, controller, and export path.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import sys
from typing import List, Sequence, TextIO

from core.config import Config, load_config, with_overrides
from core.controller import Controller, RunRequest
from core.exceptions import AuthTesterError
from core.models import AttemptResult, TestReport
from deployment import media, verify_deployment
from interface import interactive
from protocols import available_protocols, create_backend
from results import csv_exporter, json_exporter
from results.reporter import TerminalReporter
from security import authorization
from security.logging import clear_secrets, get_logger


@contextlib.contextmanager
def _open_write(path: str, *, private: bool, newline: str | None = None):
    """Open ``path`` for writing. When ``private``, force owner-only 0600.

    Files that may contain a confirmed credential are created with no group /
    other access, and existing files are re-chmod'd to 0600 before writing.
    """
    if private:
        flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
        fd = os.open(path, flags, 0o600)
        try:
            os.chmod(path, 0o600)  # tighten even if the file pre-existed
        except OSError:
            pass
        fh: TextIO = os.fdopen(fd, "w", encoding="utf-8", newline=newline)
    else:
        fh = open(path, "w", encoding="utf-8", newline=newline)
    try:
        yield fh
    finally:
        fh.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="auth-tester",
        description=(
            "Authorized credential-testing tool. Only use against systems you "
            "own or have explicit written permission to test."
        ),
    )
    parser.add_argument(
        "protocol",
        nargs="?",
        choices=available_protocols(),
        help="protocol backend (omit for interactive mode)",
    )
    parser.add_argument("--target", help="target IP / hostname")
    parser.add_argument("--username", help="username to test")
    parser.add_argument("--wordlist", help="path to candidate wordlist")
    parser.add_argument("--config", help="path to a config YAML")
    parser.add_argument("--concurrency", type=int)
    parser.add_argument("--connection-timeout", type=float)
    parser.add_argument("--auth-timeout", type=float)
    parser.add_argument(
        "--port",
        type=int,
        help="target port (default: 445 for smb, 22 for ssh)",
    )
    parser.add_argument(
        "--smb-port", type=int, help=argparse.SUPPRESS  # deprecated alias
    )
    parser.add_argument("--smb-domain", help="SMB/AD domain (optional)")
    parser.add_argument(
        "--no-attempts",
        action="store_true",
        help="do not print each attempt line",
    )
    parser.add_argument("--json", metavar="PATH", help="write JSON results")
    parser.add_argument("--csv", metavar="PATH", help="write CSV results")
    parser.add_argument(
        "--store-successful-password",
        action="store_true",
        help="persist the confirmed credential in exports (off by default)",
    )
    parser.add_argument(
        "--i-am-authorized",
        action="store_true",
        help="assert authorization non-interactively (skips the prompt)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="run the full pipeline against the in-memory mock backend "
        "(no network); pair with --mock-valid to simulate a hit",
    )
    parser.add_argument(
        "--mock-valid",
        action="append",
        default=[],
        metavar="PASSWORD",
        help="(mock backend only) treat PASSWORD as valid; repeatable",
    )
    return parser


def _apply_overrides(cfg: Config, args: argparse.Namespace) -> Config:
    protocol = "mock" if args.dry_run else args.protocol
    cfg = with_overrides(
        cfg,
        protocol=protocol,
        concurrency=args.concurrency,
    )
    if args.connection_timeout is not None:
        cfg.timeouts.connection = args.connection_timeout
    if args.auth_timeout is not None:
        cfg.timeouts.authentication = args.auth_timeout
    if args.no_attempts:
        cfg.behavior.show_attempts = False
    if args.json is not None:
        cfg.output.json = True
        cfg.output.json_path = args.json
    if args.csv is not None:
        cfg.output.csv = True
        cfg.output.csv_path = args.csv
    if args.store_successful_password:
        cfg.output.store_successful_password = True
    cfg.validate()
    return cfg


def _export(
    cfg: Config, report: TestReport, attempts: Sequence[AttemptResult]
) -> None:
    store_secret = cfg.output.store_successful_password
    if store_secret and report.success is not None:
        # Refuse to persist a plaintext credential where the filesystem cannot
        # enforce 0600 (exFAT/FAT/NTFS on USB). chmod is silently ignored there,
        # so the file would be readable by anyone with the media. The real fix
        # is an encrypted volume.
        target_dir = os.path.dirname(os.path.abspath(cfg.output.json_path)) or "."
        if not media.preserves_unix_perms(target_dir) and not (
            cfg.security.allow_credential_store_on_unsafe_fs
        ):
            get_logger().warning(
                "refusing to write credential export: filesystem at %s cannot "
                "enforce 0600. Use an encrypted volume, or set "
                "security.allow_credential_store_on_unsafe_fs to override.",
                target_dir,
            )
            store_secret = False
    if cfg.output.json:
        # The JSON may embed the confirmed password when storage is enabled, so
        # create it owner-only in that case.
        with _open_write(cfg.output.json_path, private=store_secret) as fh:
            json_exporter.write_json(
                fh,
                report,
                attempts,
                store_successful_password=store_secret,
            )
    if cfg.output.csv:
        # The bulk CSV never contains a credential -> ordinary permissions.
        with _open_write(cfg.output.csv_path, private=False, newline="") as fh:
            csv_exporter.write_csv(fh, attempts)
        if store_secret and report.success is not None:
            sidecar = cfg.output.csv_path + ".secret"
            with _open_write(sidecar, private=True, newline="") as fh:
                csv_exporter.write_secret_sidecar(fh, report)


def _run(
    cfg: Config,
    request: RunRequest,
    mock_valid: List[str],
    *,
    port: int | None = None,
    smb_domain: str | None = None,
) -> int:
    logger = get_logger()
    backend_kwargs: dict = {}
    if cfg.protocol == "mock":
        backend_kwargs["valid_passwords"] = mock_valid
    elif cfg.protocol in ("smb", "ssh"):
        backend_kwargs.update(
            connect_timeout=cfg.timeouts.connection,
            auth_timeout=cfg.timeouts.authentication,
        )
        if cfg.protocol == "smb":
            backend_kwargs["domain"] = smb_domain or ""
        if port is not None:
            backend_kwargs["port"] = port
    backend = create_backend(cfg.protocol, **backend_kwargs)
    reporter = TerminalReporter(
        sys.stdout, show_attempts=cfg.behavior.show_attempts
    )
    controller = Controller(cfg, backend, reporter)
    try:
        report, attempts = controller.run(request)
        _export(cfg, report, attempts)
        logger.info(
            "run finished: status=%s attempts=%s",
            report.status.value,
            report.total_attempts,
        )
        return 0 if report.success else 1
    finally:
        # Drop any confirmed credential from the in-memory redaction set once
        # the run and its exports have completed.
        clear_secrets()


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        cfg = load_config(args.config)

        # Operational-safety guardrail: only run from an activated
        # removable-media deployment (bypassable in dev via AUTHTESTER_ALLOW_ANY).
        verify_deployment(require_removable=cfg.security.require_removable_media)

        if args.protocol is None and not any(
            [args.target, args.username, args.wordlist]
        ):
            # Interactive mode.
            print(authorization.BANNER)
            request, cfg = interactive.collect(cfg)
            authorization.confirm_authorization(
                required=cfg.security.require_authorization_confirmation,
                preconfirmed=args.i_am_authorized,
            )
            return _run(
                cfg,
                request,
                args.mock_valid,
                port=args.port if args.port is not None else args.smb_port,
                smb_domain=args.smb_domain,
            )

        # Non-interactive mode.
        cfg = _apply_overrides(cfg, args)
        missing = [
            name
            for name, val in (
                ("--target", args.target),
                ("--username", args.username),
                ("--wordlist", args.wordlist),
            )
            if not val
        ]
        if args.protocol is None and not args.dry_run:
            missing.insert(0, "protocol (or --dry-run)")
        if missing:
            parser.error(f"missing required argument(s): {', '.join(missing)}")

        authorization.confirm_authorization(
            required=cfg.security.require_authorization_confirmation,
            preconfirmed=args.i_am_authorized,
        )
        request = RunRequest(
            host=args.target, username=args.username, wordlist=args.wordlist
        )
        return _run(
            cfg,
            request,
            args.mock_valid,
            port=args.port if args.port is not None else args.smb_port,
            smb_domain=args.smb_domain,
        )

    except AuthTesterError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    except Exception as exc:
        # Last-resort guard: an unexpected failure must not dump a raw traceback
        # (it could surface internal detail) or leave the process crashing.
        # Log the type only — never the message/args, which might carry data.
        get_logger().error("unexpected failure: %s", type(exc).__name__)
        print(
            f"error: unexpected failure ({type(exc).__name__})",
            file=sys.stderr,
        )
        return 2
