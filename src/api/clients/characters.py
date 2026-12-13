SUFFIX_URL = "api/characters"

def get_characters_id(client, character_id):
    return client.get(f"{SUFFIX_URL}/{character_id}")

def get_characters(
        client,
        order_by: str = "id",
        order_by_direction: str = "asc",
        page: int = 1,
        size: int = 50,
        gender: str | None = None,
        species: str | None = None,
        status: str | None = None,
        query: str | None = None,
    ):

    params = {
        "orderBy": order_by,
        "orderByDirection": order_by_direction,
        "page": page,
        "size": size
    }

    for key, value in {"gender": gender, "species": species,
                       "status": status, "query": query}.items():
        if value is not None:
            params[key] = value

    return client.get(SUFFIX_URL, params=params)
