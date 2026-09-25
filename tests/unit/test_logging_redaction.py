"""Secret redaction + lifetime (M2-C #5, #6)."""

import io
import logging

from security import logging as safe_logging


def test_registered_secret_is_redacted():
    # Capture on the logger directly (propagation is intentionally off).
    logger = safe_logging.get_logger()
    buf = io.StringIO()
    handler = logging.StreamHandler(buf)
    logger.addHandler(handler)
    safe_logging.register_secret("hunter2")
    try:
        logger.info("leak attempt: %s", "hunter2")
        out = buf.getvalue()
        assert "hunter2" not in out
        assert "********" in out
    finally:
        logger.removeHandler(handler)
        safe_logging.clear_secrets()


def test_clear_secrets_forgets_registered_values():
    safe_logging.register_secret("topsecret")
    safe_logging.clear_secrets()
    # After clearing, the value is no longer tracked for redaction.
    assert "topsecret" not in safe_logging._redactor._secrets


def test_logger_does_not_propagate_to_root():
    logger = safe_logging.get_logger()
    assert logger.propagate is False
