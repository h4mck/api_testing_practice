"""Functions for a database-ready, versioned JSON result document."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import perf_counter


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def run_timestamp(state):
    """Use one UTC origin and monotonic elapsed time, tolerating wall-clock corrections."""
    return (state["clock_origin"] + timedelta(seconds=perf_counter() - state["clock_started"])).isoformat()


def redact(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            if str(key).lower() in {"password", "access_token", "refresh_token", "authorization", "client_secret"}:
                cleaned[key] = "[REDACTED]"
            elif key == "input" and "password" in (value.get("loc") or []):
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = redact(item)
        return cleaned
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    return value


def normalize_status(phases):
    if any(phases.get(phase, {}).get("outcome") == "failed" for phase in ("setup", "teardown")):
        return "ERROR"
    call = phases.get("call", {})
    if call.get("outcome") == "failed":
        return "FAILED" if call.get("error_type") in {"AssertionError", "Failed"} else "ERROR"
    if any(phase["outcome"] == "skipped" for phase in phases.values()):
        return "SKIPPED"
    if call.get("outcome") == "passed" and "teardown" in phases:
        return "PASSED"
    return "RUNNING"


def summarize(results):
    summary = {"total": len(results), "unique_cases": len({result["case_id"] for result in results})}
    for status in ("PASSED", "FAILED", "ERROR", "SKIPPED", "RUNNING"):
        summary[status.lower()] = sum(result["status"] == status for result in results)
    return summary


def build_document(state):
    results = list(state["results"].values())
    return redact({
        "schema_version": "1.1",
        "catalogue_version": state["catalogue"]["catalogue_version"],
        "test_cases": state["catalogue"]["cases"],
        "run": state["run"],
        "summary": summarize(results),
        "results": results,
    })


def write_results(state):
    document = build_document(state)
    target = Path(state["output_path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(target)
    return target
