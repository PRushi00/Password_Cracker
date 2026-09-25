"""impacket-backed SMB connector (M2-B).

The concrete adapter that plugs impacket into the :class:`SmbConnector` seam.
It is the *only* module that imports impacket, and it translates impacket's own
exceptions into the internal exception vocabulary from ``errors.py`` so nothing
upstream depends on the library. Swapping impacket for another library later
means writing one more file like this — the backend, controller, scheduler and
reporting are untouched.

impacket is imported lazily (inside methods) so the rest of the app stays
importable, and ``check_ready`` fails fast with a clear message if it is
missing.
"""

from __future__ import annotations

import socket

from core.exceptions import BackendError
from protocols.smb import errors
from protocols.smb.client import SmbConnector


class ImpacketConnector(SmbConnector):
    def __init__(self, my_name: str = "AUTHTESTER") -> None:
        self._my_name = my_name

    @staticmethod
    def _load():
        try:
            from impacket.smbconnection import SMBConnection, SessionError
        except ImportError as exc:  # pragma: no cover - env dependent
            raise BackendError(
                "impacket is not installed; run 'pip install impacket'"
            ) from exc
        try:
            from impacket.nmb import NetBIOSError, NetBIOSTimeout
        except Exception:  # pragma: no cover - very old impacket
            NetBIOSError = NetBIOSTimeout = ()  # type: ignore
        return SMBConnection, SessionError, NetBIOSError, NetBIOSTimeout

    def check_ready(self) -> None:
        self._load()

    def attempt(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        *,
        domain: str,
        connect_timeout: float,
        auth_timeout: float,
    ) -> None:
        SMBConnection, SessionError, NetBIOSError, NetBIOSTimeout = self._load()

        conn = None
        try:
            # Connection timeout bounds the transport + negotiation phase.
            conn = SMBConnection(
                host,
                host,
                myName=self._my_name,
                sess_port=port,
                timeout=connect_timeout,
            )
            # Authentication timeout bounds the login phase.
            try:
                conn.setTimeout(auth_timeout)
            except Exception:  # pragma: no cover - method presence varies
                pass
            conn.login(username, password, domain or "")
            return  # session established -> success
        except SessionError as exc:
            # A logon-related NT status: hand the raw code to the shared mapper.
            code = None
            try:
                code = exc.getErrorCode() & 0xFFFFFFFF
            except Exception:  # pragma: no cover
                code = None
            if code is not None:
                raise errors.SmbAuthFailed(code) from exc
            raise errors.SmbConnectError(str(exc)) from exc
        except NetBIOSTimeout as exc:  # type: ignore[misc]
            raise errors.SmbTimeout(str(exc)) from exc
        except socket.timeout as exc:
            raise errors.SmbTimeout(str(exc)) from exc
        except NetBIOSError as exc:  # type: ignore[misc]
            raise errors.SmbConnectError(str(exc)) from exc
        except (ConnectionError, OSError) as exc:
            raise errors.SmbConnectError(str(exc)) from exc
        finally:
            # Release the session on every path (success, failure, error).
            if conn is not None:
                try:
                    conn.logoff()
                except Exception:
                    pass
                try:
                    conn.close()
                except Exception:
                    pass
