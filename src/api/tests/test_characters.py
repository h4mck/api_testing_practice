import pytest

from src.api.clients import characters
from src.api.helpers.assertions import (
    assert_character, assert_json_response, assert_page, assert_validation_error,
)


@pytest.mark.case_id("TC-001")
@pytest.mark.parametrize("character_id, character_name", [
    pytest.param(1, "Philip J. Fry", id="fry"),
    pytest.param(16, "Bender Bending Rodríguez", id="bender"),
])
def test_get_character_by_id(api_client, character_id, character_name):
    """TC-001: получение существующего персонажа по ID."""
    data = assert_character(assert_json_response(
        characters.get_characters_id(api_client, character_id), 200,
    ))
    assert data["id"] == character_id
    assert data["name"] == character_name


@pytest.mark.case_id("TC-002")
def test_negative_get_character_by_id(api_client):
    """TC-002: отсутствующий персонаж возвращает 404."""
    data = assert_json_response(characters.get_characters_id(api_client, 0), 404)
    assert data["detail"] == "Character not found"


@pytest.mark.case_id("TC-003")
def test_get_characters(api_client):
    """TC-003: список с размером страницы по умолчанию."""
    data = assert_page(assert_json_response(characters.get_characters(api_client), 200),
                       page=1, size=50, character_items=True)
    ids = [item["id"] for item in data["items"]]
    assert ids == sorted(ids)


@pytest.mark.case_id("TC-006")
def test_get_character_with_non_integer_id(api_client):
    """TC-006: строка вместо целочисленного ID отклоняется."""
    assert_validation_error(characters.get_characters_id(api_client, "abc"), ["path", "character_id"])


@pytest.mark.case_id("TC-007")
def test_get_characters_with_minimum_page_size(api_client):
    """TC-007: нижняя допустимая граница size равна 1."""
    data = assert_page(assert_json_response(characters.get_characters(api_client, size=1), 200),
                       page=1, size=1, character_items=True)
    assert data["total"] >= 1, "The reference API must contain at least one character"


@pytest.mark.case_id("TC-008")
def test_get_second_page_without_duplicate_characters(api_client):
    """TC-008: соседние страницы не пересекаются при сортировке по ID."""
    pages = [assert_page(assert_json_response(
        characters.get_characters(api_client, page=number, size=5), 200,
    ), page=number, size=5, character_items=True) for number in (1, 2)]
    assert pages[0]["total"] >= 10, "The reference API must contain at least ten characters"
    assert pages[0]["total"] == pages[1]["total"]
    first_ids = [item["id"] for item in pages[0]["items"]]
    second_ids = [item["id"] for item in pages[1]["items"]]
    assert not set(first_ids) & set(second_ids)
    assert first_ids == sorted(first_ids) and second_ids == sorted(second_ids)
    assert max(first_ids) < min(second_ids)


@pytest.mark.case_id("TC-009")
def test_get_characters_sorted_by_id_descending(api_client):
    """TC-009: сервер применяет orderByDirection=desc."""
    data = assert_page(assert_json_response(characters.get_characters(
        api_client, order_by_direction="desc", size=10,
    ), 200), page=1, size=10, character_items=True)
    ids = [item["id"] for item in data["items"]]
    assert len(ids) >= 2
    assert ids == sorted(ids, reverse=True)


@pytest.mark.case_id("TC-010")
def test_filter_characters_by_gender(api_client):
    """TC-010: фильтр gender=female возвращает только FEMALE."""
    data = assert_page(assert_json_response(characters.get_characters(
        api_client, gender="female", size=10,
    ), 200), page=1, size=10, character_items=True)
    assert data["items"], "The reference API must contain female characters"
    assert all(item["gender"] == "FEMALE" for item in data["items"])


@pytest.mark.case_id("TC-011")
def test_filter_characters_by_species(api_client):
    """TC-011: фильтр species=robot возвращает только ROBOT."""
    data = assert_page(assert_json_response(characters.get_characters(
        api_client, species="robot", size=10,
    ), 200), page=1, size=10, character_items=True)
    assert data["items"], "The reference API must contain robot characters"
    assert all(item["species"] == "ROBOT" for item in data["items"])


@pytest.mark.case_id("TC-012")
def test_reject_page_below_minimum(api_client):
    """TC-012: page=0 нарушает ограничение minimum=1."""
    assert_validation_error(characters.get_characters(api_client, page=0), ["query", "page"])


@pytest.mark.case_id("TC-013")
def test_reject_page_size_above_maximum(api_client):
    """TC-013: size=101 нарушает ограничение maximum=100."""
    assert_validation_error(characters.get_characters(api_client, size=101), ["query", "size"])
