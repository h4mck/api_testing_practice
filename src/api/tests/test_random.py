import pytest

from src.api.clients import random
from src.api.helpers.assertions import assert_character, assert_json_response


@pytest.mark.case_id("TC-004")
def test_get_random_character(api_client):
    """TC-004: случайный персонаж соответствует контракту ответа."""
    assert_character(assert_json_response(random.get_random_character(api_client), 200))
