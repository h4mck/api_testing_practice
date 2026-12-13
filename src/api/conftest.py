"""Procedural fixtures and automatic result collection for API test runs."""

import json
import os
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import pytest

from src.api.helpers.api_client import PROJECT_ROOT, get_client, load_settings
from src.api.helpers.email import generate_random_email
from src.api.helpers.database import persist_session
from src.api.helpers.results import normalize_status, redact, run_timestamp, write_results

RUN_STATE = pytest.StashKey[dict]()
REQUESTS = pytest.StashKey[list]()
STARTED_AT = pytest.StashKey[str]()


def pytest_addoption(parser):
    parser.addoption("--results-dir", default="artifacts", help="Directory for JSON run results")


def pytest_configure(config):
    try:
        settings = load_settings()
    except ValueError as error:
        raise pytest.UsageError(str(error)) from error
    catalogue = json.loads((PROJECT_ROOT / "docs/test_cases.json").read_text(encoding="utf-8"))
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"], cwd=PROJECT_ROOT,
            capture_output=True, text=True, check=False,
        )
        status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=PROJECT_ROOT,
            capture_output=True, text=True, check=False,
        )
        code_revision = revision.stdout.strip() if revision.returncode == 0 else None
        worktree_dirty = bool(status.stdout.strip()) if status.returncode == 0 else None
    except OSError:
        code_revision = worktree_dirty = None
    run_id = str(uuid4())
    clock_origin = datetime.now(timezone.utc)
    clock_started = perf_counter()
    output_dir = Path(config.getoption("--results-dir"))
    if not output_dir.is_absolute():
        output_dir = PROJECT_ROOT / output_dir
    config.stash[RUN_STATE] = {
        "clock_origin": clock_origin, "clock_started": clock_started,
        "settings": settings,
        "catalogue": catalogue,
        "output_path": str(output_dir / f"{run_id}.json"),
        "results": {},
        "run": {
            "run_id": run_id, "implementation": "python-procedural",
            "comparison_id": os.getenv("COMPARISON_ID"), "kind": os.getenv("AUDIT_KIND", "api"),
            "framework": "pytest", "framework_version": pytest.__version__,
            "python_version": platform.python_version(), "base_url": settings["base_url"],
            "timeout_seconds": settings["timeout"], "code_revision": code_revision,
            "worktree_dirty": worktree_dirty,
            "started_at": clock_origin.isoformat(), "finished_at": None, "status": "RUNNING", "exit_code": None,
            "time_source": "UTC origin plus monotonic elapsed time",
        },
    }


def pytest_collection_modifyitems(items):
    for item in items:
        marker = item.get_closest_marker("case_id")
        known_ids = {case["case_id"] for case in item.config.stash[RUN_STATE]["catalogue"]["cases"]}
        if marker is None or len(marker.args) != 1 or marker.args[0] not in known_ids:
            raise pytest.UsageError(f"{item.nodeid}: a valid case_id marker is required")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    item.stash[STARTED_AT] = run_timestamp(item.config.stash[RUN_STATE])


@pytest.fixture
def user_data():
    return {
        "email": generate_random_email(), "username": f"practice_{uuid4().hex}",
        "password": "PracticeTest123!", "name": "Practice", "surname": "Automation",
        "middle_name": "Test", "is_subscribed": False,
    }


@pytest.fixture
def api_client(request):
    events = request.node.stash.setdefault(REQUESTS, [])

    def capture_request(http_request):
        body = json.loads(http_request.content) if http_request.content else None
        event = {
            "method": http_request.method, "path": http_request.url.path,
            "query": dict(http_request.url.params), "json": redact(body),
            "started_at": run_timestamp(request.config.stash[RUN_STATE]), "duration_ms": None,
            "status_code": None, "response_json": None,
        }
        events.append(event)
        http_request.extensions["practice_audit"] = (perf_counter(), event)

    def capture_response(response):
        started, event = response.request.extensions["practice_audit"]
        event["status_code"] = response.status_code
        response.read()
        event["duration_ms"] = round((perf_counter() - started) * 1000, 3)
        try:
            event["response_json"] = redact(response.json())
        except ValueError:
            event["response_json"] = {"content_type": response.headers.get("content-type"), "json_parse_error": True}

    with get_client(
        settings=request.config.stash[RUN_STATE]["settings"],
        event_hooks={"request": [capture_request], "response": [capture_response]},
    ) as client:
        yield client


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    state = item.config.stash[RUN_STATE]
    case_id = item.get_closest_marker("case_id").args[0]
    case = next(case for case in state["catalogue"]["cases"] if case["case_id"] == case_id)
    callspec = getattr(item, "callspec", None)
    record = state["results"].setdefault(item.nodeid, {
        "execution_id": str(uuid4()), "run_id": state["run"]["run_id"],
        "case_id": case_id, "case_version": case["case_version"],
        "variant_id": callspec.id if callspec is not None else "default",
        "parameters": redact(callspec.params) if callspec is not None else {},
        "attempt": 1, "node_id": item.nodeid, "status": "RUNNING",
        "started_at": item.stash[STARTED_AT],
        "finished_at": None, "duration_ms": 0, "error_message": None,
        "phases": {}, "requests": [],
    })
    error_type = call.excinfo.typename if call.excinfo is not None else None
    record["phases"][report.when] = {
        "outcome": report.outcome, "duration_ms": round(report.duration * 1000, 3),
        "error_type": error_type,
    }
    if report.failed:
        record["error_message"] = f"{report.when}: {error_type}: {call.excinfo.value}"[:4000]
    elif report.skipped:
        record["error_message"] = str(report.longrepr)[-2000:]
    record["status"] = normalize_status(record["phases"])
    record["duration_ms"] = round(sum(phase["duration_ms"] for phase in record["phases"].values()), 3)
    record["requests"] = item.stash.get(REQUESTS, [])
    if report.when == "teardown":
        record["finished_at"] = run_timestamp(state)
    write_results(state)
    return report


def pytest_sessionfinish(session, exitstatus):
    if session.config.option.collectonly:
        return
    state = session.config.stash[RUN_STATE]
    finished_at = run_timestamp(state)
    for record in state["results"].values():
        if record["status"] == "RUNNING":
            record.update(status="ERROR", finished_at=finished_at,
                          error_message="Run ended before the test lifecycle completed")
    state["run"].update(
        finished_at=finished_at, exit_code=int(exitstatus),
        status="PASSED" if exitstatus == 0 else "FAILED" if exitstatus == 1 else "ERROR",
    )
    if not persist_session(state):
        session.exitstatus = pytest.ExitCode.INTERNAL_ERROR


def pytest_terminal_summary(terminalreporter, config):
    if not config.option.collectonly:
        terminalreporter.write_sep("-", f"JSON results: {config.stash[RUN_STATE]['output_path']}")
