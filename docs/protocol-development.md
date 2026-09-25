# Adding a protocol (developer API)

You can add a backend **without touching core**. Implement the interface and
register it.

## 1. Implement the backend

```python
# protocols/ftp/authenticator.py
from core.models import AttemptStatus, Target
from protocols.base import AuthenticationBackend

class FTPBackend(AuthenticationBackend):
    name = "ftp"

    def validate_target(self, target: Target) -> None:
        ...  # fail fast on bad config / missing library

    def authenticate(self, target, username, password) -> AttemptStatus:
        # Return SUCCESS / FAILURE / TIMEOUT / CONNECTION_ERROR /
        # AUTHENTICATION_ERROR / LOCKED_OUT. Never raise for a bad password.
        ...
```

Follow the existing shape: a `client.py` connector seam, a `<lib>_connector.py`
that is the only module importing the wire library, a `fake.py` controlled test
connector, and an `errors.py` mapping the library's outcomes to `AttemptStatus`.

## 2. Register it (no core edit)

```python
from protocols import register_backend
from protocols.ftp.authenticator import FTPBackend

register_backend("ftp", FTPBackend)
```

## 3. Test it

Unit-test the backend against your `fake.py` (all outcome classes + resource
cleanup), and add an opt-in integration test against an isolated lab that
self-skips when the lab env is absent. See `testing.md`.

The scheduler, controller, and reporting need no changes.
