"""Infrastructure checks, separate from the 15 API scenarios."""

import copy
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
import pytest

from src.api.helpers.api_client import get_client, load_settings
from src.api.helpers.assertions import assert_character, assert_datetime, assert_page, assert_validation_error
from src.api.helpers.database import import_document, persist_session
from src.api.helpers.results import build_document, normalize_status, redact, run_timestamp, write_results

ROOT = Path(__file__).resolve().parents[1]


def test_monotonic_timestamp(monkeypatch):
    origin = datetime(2026, 10, 19, tzinfo=timezone.utc)
    monkeypatch.setattr("src.api.helpers.results.perf_counter", lambda: 25.0)
    assert run_timestamp({"clock_origin": origin, "clock_started": 10.0}) == "2026-10-19T00:00:15+00:00"


@pytest.fixture
def state(tmp_path):
    now = datetime.now(timezone.utc).isoformat()
    run_id = str(uuid4())
    record = {
        "execution_id": str(uuid4()), "run_id": run_id, "case_id": "TC-001", "case_version": "1.0",
        "variant_id": "fry", "attempt": 1, "node_id": "diagnostic", "parameters": {},
        "started_at": now, "finished_at": now, "duration_ms": 1.0, "status": "PASSED",
        "error_message": None, "phases": {"call": {"outcome": "passed", "duration_ms": 1}}, "requests": [],
    }
    return {
        "catalogue": json.loads((ROOT / "docs/test_cases.json").read_text(encoding="utf-8")),
        "run": {
            "run_id": run_id, "kind": "diagnostic", "comparison_id": None,
            "implementation": "python-procedural", "framework": "pytest", "framework_version": pytest.__version__,
            "python_version": "3.12", "base_url": "https://futuramaapi.com/", "timeout_seconds": 10,
            "started_at": now, "finished_at": now, "status": "PASSED", "exit_code": 0,
        }, "results": {"diagnostic": record}, "output_path": str(tmp_path / f"{run_id}.json"),
    }


@pytest.fixture
def database_url():
    url = os.getenv("DATABASE_URL")
    if not url:
        pytest.skip("PostgreSQL integration checks require Docker Compose")
    return url


@pytest.mark.parametrize("phases, expected", [
    ({"setup": {"outcome": "passed"}}, "RUNNING"),
    ({"call": {"outcome": "passed"}, "teardown": {"outcome": "passed"}}, "PASSED"),
    ({"call": {"outcome": "failed", "error_type": "AssertionError"}}, "FAILED"),
    ({"call": {"outcome": "failed", "error_type": "RuntimeError"}}, "ERROR"),
    ({"setup": {"outcome": "failed"}}, "ERROR"),
    ({"call": {"outcome": "passed"}, "teardown": {"outcome": "failed"}}, "ERROR"),
    ({"call": {"outcome": "skipped"}}, "SKIPPED"),
])
def test_status_precedence(phases, expected):
    assert normalize_status(phases) == expected


def test_redaction_does_not_mutate_input():
    raw = {"password": "secret", "detail": [{"loc": ["body", "password"], "input": "secret"}], "access_token": "token"}
    original = copy.deepcopy(raw)
    assert "secret" not in json.dumps(redact(raw)) and raw == original


def test_json_snapshot_is_complete(state):
    target = write_results(state)
    assert json.loads(target.read_text(encoding="utf-8")) == build_document(state)
    assert not target.with_suffix(".json.tmp").exists()


def test_database_unavailable_preserves_file_and_error(state, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://missing:missing@127.0.0.1:1/missing")
    assert persist_session(state) is False
    saved = json.loads(Path(state["output_path"]).read_text(encoding="utf-8"))
    assert saved["run"]["status"] == "ERROR" and saved["run"]["exit_code"] == 3
    assert saved["run"]["persistence"]["status"] == "ERROR"
    assert saved["summary"]["passed"] == 1


def test_json_only_mode(state, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert persist_session(state) is True
    assert state["run"]["persistence"]["backend"] == "json"


@pytest.mark.parametrize("timeout", ["0", "-1", "nan", "inf", "invalid"])
def test_rejects_invalid_timeout(timeout, monkeypatch):
    monkeypatch.setenv("BASE_URL", "https://futuramaapi.com/")
    monkeypatch.setenv("API_TIMEOUT", timeout)
    with pytest.raises(ValueError):
        load_settings()


def test_client_closes_and_configuration_is_valid(monkeypatch):
    monkeypatch.setenv("BASE_URL", "https://futuramaapi.com/")
    monkeypatch.setenv("API_TIMEOUT", "10")
    with get_client(settings=load_settings()) as client:
        assert client.timeout.read == 10 and not client.is_closed
    assert client.is_closed
    monkeypatch.setenv("BASE_URL", "not-a-url")
    with pytest.raises(ValueError):
        load_settings()


def test_assertion_helpers_reject_bad_data():
    with pytest.raises(AssertionError):
        assert_character({})
    with pytest.raises(AssertionError):
        assert_datetime("yesterday")
    with pytest.raises(AssertionError):
        assert_page({}, page=1, size=50)
    response = httpx.Response(422, json={"detail": []}, request=httpx.Request("POST", "https://example.com/"))
    with pytest.raises(AssertionError):
        assert_validation_error(response, ["body", "email"])


def test_idempotency_and_conflicting_run(state, database_url):
    document = build_document(state)
    assert import_document(document, database_url) is True
    assert import_document(document, database_url) is False
    changed = copy.deepcopy(document)
    changed["run"]["base_url"] = "https://different.invalid/"
    with pytest.raises(psycopg.errors.CheckViolation):
        import_document(changed, database_url)


def test_rollback_removes_run_and_new_case_version(state, database_url):
    document = build_document(state)
    version = "rollback-" + uuid4().hex
    document["test_cases"][0]["case_version"] = version
    document["results"][0].update(case_version=version, duration_ms=-1)
    with pytest.raises(psycopg.errors.CheckViolation):
        import_document(document, database_url)
    with psycopg.connect(database_url) as connection:
        assert connection.execute("SELECT count(*) FROM audit.test_runs WHERE run_id = %s", (state["run"]["run_id"],)).fetchone()[0] == 0
        assert connection.execute("SELECT count(*) FROM audit.test_cases WHERE case_version = %s", (version,)).fetchone()[0] == 0


def test_foreign_keys_and_duplicate_variants(state, database_url):
    document = build_document(state)
    document["results"][0]["case_id"] = "TC-999"
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        import_document(document, database_url)
    document = build_document(state)
    duplicate = copy.deepcopy(document["results"][0])
    duplicate["execution_id"] = str(uuid4())
    document["results"].append(duplicate)
    with pytest.raises(psycopg.errors.UniqueViolation):
        import_document(document, database_url)


def test_summary_validation_and_case_version_immutability(state, database_url):
    document = build_document(state)
    document["summary"]["passed"] = 99
    with pytest.raises(psycopg.errors.CheckViolation):
        import_document(document, database_url)
    document = build_document(state)
    import_document(document, database_url)
    document = build_document(state)
    document["run"]["run_id"] = str(uuid4())
    document["results"][0]["run_id"] = document["run"]["run_id"]
    document["test_cases"][0]["title"] = "changed without version"
    with pytest.raises(psycopg.errors.CheckViolation):
        import_document(document, database_url)


def test_query_is_parameterized_not_interpolated(state, database_url):
    document = build_document(state)
    version = "injection-" + uuid4().hex
    title = "x'); DROP TABLE audit.test_runs; --"
    document["test_cases"][0].update(case_version=version, title=title)
    document["results"][0]["case_version"] = version
    assert import_document(document, database_url)
    with psycopg.connect(database_url) as connection:
        assert connection.execute("SELECT title FROM audit.test_cases WHERE case_version = %s", (version,)).fetchone()[0] == title


def test_database_failure_file_can_be_imported_later(state, database_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://missing:missing@127.0.0.1:1/missing")
    assert not persist_session(state)
    recovered = json.loads(Path(state["output_path"]).read_text(encoding="utf-8"))
    assert import_document(recovered, database_url) is True
    assert import_document(recovered, database_url) is False
