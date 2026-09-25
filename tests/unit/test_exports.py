import csv
import io
import json

from core.models import AttemptResult, AttemptStatus, Target, TestReport
from results import csv_exporter, json_exporter


def _report_with_success():
    target = Target(host="10.0.0.5", protocol="mock", username="admin")
    report = TestReport(target=target, total_attempts=3)
    report.success = AttemptResult.success(3, 0.12, "hunter2")
    attempts = [
        AttemptResult(1, AttemptStatus.FAILURE, 0.10),
        AttemptResult(2, AttemptStatus.FAILURE, 0.11),
        report.success,
    ]
    return report, attempts


def test_json_never_contains_failed_passwords():
    report, attempts = _report_with_success()
    buf = io.StringIO()
    json_exporter.write_json(
        buf, report, attempts, store_successful_password=False
    )
    payload = json.loads(buf.getvalue())
    assert "hunter2" not in buf.getvalue()
    assert "successful_password" not in payload
    assert len(payload["attempts"]) == 3
    assert all("password" not in a for a in payload["attempts"])


def test_json_includes_secret_only_when_enabled():
    report, attempts = _report_with_success()
    buf = io.StringIO()
    json_exporter.write_json(
        buf, report, attempts, store_successful_password=True
    )
    payload = json.loads(buf.getvalue())
    assert payload["successful_password"] == "hunter2"


def test_csv_columns_are_credential_free():
    report, attempts = _report_with_success()
    buf = io.StringIO()
    csv_exporter.write_csv(buf, attempts)
    buf.seek(0)
    rows = list(csv.DictReader(buf))
    assert [r["status"] for r in rows] == ["FAILURE", "FAILURE", "SUCCESS"]
    assert "password" not in rows[0]
    assert "hunter2" not in buf.getvalue()


def test_csv_secret_sidecar_isolates_credential():
    report, _ = _report_with_success()
    buf = io.StringIO()
    wrote = csv_exporter.write_secret_sidecar(buf, report)
    assert wrote is True
    assert "hunter2" in buf.getvalue()
    assert "admin" in buf.getvalue()
