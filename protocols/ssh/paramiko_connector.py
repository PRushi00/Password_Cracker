"""paramiko-backed SSH connector (M2-D).

The concrete adapter that plugs paramiko into the :class:`SshConnector` seam —
the SSH analogue of the impacket connector. It is the only module that imports
paramiko, translating paramiko's exceptions into the internal SSH exception
vocabulary. Swapping paramiko for another SSH library later means writing one
more file like this and nothing else.

Only password authentication is attempted: ``allow_agent=False`` and
``look_for_keys=False`` ensure the tool never silently authenticates via the
operator's local SSH agent or key files (which would make results meaningless).
``AutoAddPolicy`` is used so an unknown host key does not abort a lab test; this
is appropriate for an authorized credential test, not for a general SSH client.
"""

from __future__ import annotations

import socket

from core.exceptions import BackendError
from protocols.ssh import errors
from protocols.ssh.client import SshConnector


class ParamikoConnector(SshConnector):
    @staticmethod
    def _load():
        try:
            import logging

            import paramiko
        except ImportError as exc:  # pragma: no cover - env dependent
            raise BackendError(
                "paramiko is not installed; run 'pip install paramiko'"
            ) from exc
        # paramiko logs transport/banner errors (with tracebacks) on its own
        # logger. We translate and report those outcomes ourselves, so silence
        # its internal chatter to keep our output clean.
        logging.getLogger("paramiko").setLevel(logging.CRITICAL)
        return paramiko

    def check_ready(self) -> None:
        self._load()

    def attempt(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        *,
        connect_timeout: float,
        auth_timeout: float,
    ) -> None:
        paramiko = self._load()

        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())  # nosec B507 - intentional: authorized lab credential test, documented in docs/security-model.md
        try:
            client.connect(
                hostname=host,
                port=port,
                username=username,
                password=password,
                timeout=connect_timeout,       # TCP connect
                banner_timeout=connect_timeout,  # banner exchange
                auth_timeout=auth_timeout,     # authentication phase
                allow_agent=False,
                look_for_keys=False,
            )
            return  # authenticated -> success
        except paramiko.AuthenticationException as exc:
            # Subclass of SSHException; must be caught first. Normal FAILURE.
            raise errors.SshAuthFailed(str(exc)) from exc
        except socket.timeout as exc:
            raise errors.SshTimeout(str(exc)) from exc
        except paramiko.SSHException as exc:
            # Protocol/negotiation/banner error. A banner read that times out
            # surfaces here with a timeout-ish message; classify accordingly.
            msg = str(exc).lower()
            if "timed out" in msg or "timeout" in msg:
                raise errors.SshTimeout(str(exc)) from exc
            raise errors.SshConnectError(str(exc)) from exc
        except (ConnectionError, OSError) as exc:
            # Includes paramiko's NoValidConnectionsError (subclass of OSError).
            raise errors.SshConnectError(str(exc)) from exc
        finally:
            try:
                client.close()
            except Exception:
                pass
