"""Reusable procedural checks for the selected OpenAPI requirements."""

from datetime import datetime
from math import ceil


def assert_json_response(response, expected_status):
    assert response.status_code == expected_status, (
        f"{response.request.method} {response.request.url.path}: "
        f"expected HTTP {expected_status}, received {response.status_code}"
    )
    assert response.headers.get("content-type", "").split(";", 1)[0] == "application/json"
    return response.json()


def assert_datetime(value):
    assert isinstance(value, str), "Expected an ISO date-time string"
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        assert False, "Invalid ISO date-time value"


def assert_character(data):
    assert isinstance(data, dict)
    required = {"id", "name", "gender", "status", "species", "createdAt"}
    assert required <= data.keys(), f"Missing character fields: {required - data.keys()}"
    assert type(data["id"]) is int
    assert isinstance(data["name"], str)
    assert data["gender"] in {"MALE", "FEMALE", "UNKNOWN"}
    assert data["status"] in {"ALIVE", "DEAD", "UNKNOWN"}
    assert data["species"] in {"HUMAN", "ROBOT", "HEAD", "ALIEN", "MUTANT", "MONSTER", "UNKNOWN"}
    assert_datetime(data["createdAt"])
    if data.get("image") is not None:
        assert isinstance(data["image"], str)
        assert data["image"].startswith(("http://", "https://"))
    return data


def assert_page(data, *, page, size, character_items=False):
    assert isinstance(data, dict)
    assert {"items", "total", "page", "size", "pages"} <= data.keys()
    assert isinstance(data["items"], list)
    assert type(data["total"]) is int and data["total"] >= 0
    assert type(data["pages"]) is int and data["pages"] >= 0
    assert type(data["page"]) is int and data["page"] == page
    assert type(data["size"]) is int and data["size"] == size
    assert data["pages"] == ceil(data["total"] / size)
    expected_count = min(size, max(data["total"] - (page - 1) * size, 0))
    assert len(data["items"]) == expected_count
    ids = [item["id"] for item in data["items"]]
    assert len(ids) == len(set(ids)), "A page contains duplicate IDs"
    if character_items:
        for item in data["items"]:
            assert_character(item)
    return data


def assert_validation_error(response, location):
    data = assert_json_response(response, 422)
    assert isinstance(data.get("detail"), list) and data["detail"]
    errors = [error for error in data["detail"] if error.get("loc") == location]
    assert errors, f"No validation error for {location}"
    for error in errors:
        assert isinstance(error.get("msg"), str) and error["msg"]
        assert isinstance(error.get("type"), str) and error["type"]
    return data
