from uuid import uuid4


def generate_random_email():
    """Return a unique synthetic address in the reserved example domain."""
    return f"practice_{uuid4().hex}@example.com"
