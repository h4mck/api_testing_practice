"""Exercise real pytest hooks without sending requests to the external API."""

import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.api.helpers.results import redact

PROBE = '''import pytest

@pytest.fixture
def setup_error():
    raise RuntimeError("synthetic setup error")

@pytest.fixture
def teardown_error():
    yield
    raise RuntimeError("synthetic teardown error")

@pytest.mark.case_id("TC-001")
@pytest.mark.parametrize("value", [1, 2], ids=["first", "second"])
def test_pass(value):
    assert value > 0

@pytest.mark.case_id("TC-002")
def test_assert_failure():
    assert False, "synthetic assertion failure"

@pytest.mark.case_id("TC-003")
def test_setup_error(setup_error):
    pass

@pytest.mark.case_id("TC-004")
def test_teardown_error(teardown_error):
    pass

@pytest.mark.case_id("TC-005")
def test_skip():
    pytest.skip("synthetic skip")

@pytest.mark.case_id("TC-006")
def test_runtime_error():
    raise RuntimeError("synthetic runtime error")
'''


def verify():
    output = ROOT / "artifacts/pipeline-selfcheck" / str(uuid4())
    output.mkdir(parents=True)
    probe = output / "test_probe.py"
    probe.write_text(PROBE, encoding="utf-8")
    environment = os.environ.copy()
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["AUDIT_KIND"] = "diagnostic"
    environment.pop("COMPARISON_ID", None)
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "src.api.conftest", "-c", str(ROOT / "pytest.ini"),
         str(probe), "--results-dir", str(output / "results"), "--tb=line", "-q"],
        cwd=ROOT, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=30,
    )
    if run.returncode != 1:
        raise AssertionError(f"Expected synthetic failures, received {run.returncode}:\n{run.stdout}\n{run.stderr}")
    files = list((output / "results").glob("*.json"))
    assert len(files) == 1
    document = json.loads(files[0].read_text(encoding="utf-8"))
    assert document["summary"] == {
        "total": 7, "unique_cases": 6, "passed": 2, "failed": 1,
        "error": 3, "skipped": 1, "running": 0,
    }, document["summary"]
    by_case = {}
    for result in document["results"]:
        by_case.setdefault(result["case_id"], []).append(result)
        assert result["run_id"] == document["run"]["run_id"]
        assert result["finished_at"] is not None
    assert {item["variant_id"] for item in by_case["TC-001"]} == {"first", "second"}
    assert by_case["TC-002"][0]["status"] == "FAILED"
    assert by_case["TC-003"][0]["phases"]["setup"]["outcome"] == "failed"
    assert "call" not in by_case["TC-003"][0]["phases"]
    assert by_case["TC-004"][0]["phases"]["call"]["outcome"] == "passed"
    assert by_case["TC-004"][0]["status"] == "ERROR"
    assert by_case["TC-005"][0]["status"] == "SKIPPED"
    assert by_case["TC-006"][0]["status"] == "ERROR"
    assert len({result["execution_id"] for result in document["results"]}) == 7
    assert document["run"]["exit_code"] == 1 and document["run"]["status"] == "FAILED"
    assert redact({"password": "secret", "nested": [{"loc": ["body", "password"], "input": "secret"}]}) == {
        "password": "[REDACTED]", "nested": [{"loc": ["body", "password"], "input": "[REDACTED]"}],
    }
    assert redact({"access_token": "secret", "nested": {"refresh_token": "secret"}}) == {
        "access_token": "[REDACTED]", "nested": {"refresh_token": "[REDACTED]"},
    }
    print("Result pipeline verified: 7 synthetic executions; parameterization, failures, setup/teardown errors, skip and redaction.")


if __name__ == "__main__":
    verify()
