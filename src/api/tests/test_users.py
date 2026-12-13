import pytest

from src.api.clients import users
from src.api.helpers.assertions import (
    assert_datetime, assert_json_response, assert_page, assert_validation_error,
)


@pytest.mark.case_id("TC-005")
@pytest.mark.creates_user
def test_post_user(api_client, user_data):
    """TC-005: создание уникального пользователя и поиск по username."""
    created = assert_json_response(users.post_users(api_client, **user_data), 201)
    assert type(created["id"]) is int
    for field in ("email", "username", "name", "surname"):
        assert created[field] == user_data[field]
    assert created["middleName"] == user_data["middle_name"]
    assert created["isSubscribed"] is user_data["is_subscribed"]
    assert type(created["isConfirmed"]) is bool
    assert_datetime(created["createdAt"])
    page = assert_page(assert_json_response(users.get_users(
        api_client, username=user_data["username"],
    ), 200), page=1, size=50)
    found = [user for user in page["items"] if user["username"] == user_data["username"]]
    assert len(found) == 1
    for field in ("id", "username", "name", "surname", "isConfirmed"):
        assert found[0][field] == created[field]


@pytest.mark.case_id("TC-014")
def test_reject_user_with_invalid_email(api_client, user_data):
    """TC-014: некорректный email отклоняется до создания пользователя."""
    user_data["email"] = "not-an-email"
    assert_validation_error(users.post_users(api_client, **user_data), ["body", "email"])


@pytest.mark.case_id("TC-015")
def test_reject_user_with_short_password(api_client, user_data):
    """TC-015: пароль из семи символов нарушает minLength=8."""
    user_data["password"] = "short12"
    assert_validation_error(users.post_users(api_client, **user_data), ["body", "password"])
