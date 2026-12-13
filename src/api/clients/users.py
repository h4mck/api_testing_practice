SUFFIX_URL = "api/users"


def post_users(
        client,
        email: str,
        username: str,
        password: str,
        name: str = "Practice",
        surname: str = "Automation",
        middle_name: str | None = "Test",
        is_subscribed: bool = False,
    ):

    json_body = {
        "name": name,
        "surname": surname,
        "middleName": middle_name,
        "email": email,
        "username": username,
        "password": password,
        "isSubscribed": is_subscribed
    }

    return client.post(SUFFIX_URL, json=json_body)

def get_users(client, username: str, page: int = 1, size: int = 50):

    params = {
        "query": username,
        "page": page,
        "size": size
    }

    return client.get(SUFFIX_URL, params=params)
