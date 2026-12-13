SUFFIX_URL = "api/random"

def get_random_character(client):
    return client.get(f"{SUFFIX_URL}/character")
