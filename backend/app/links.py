from urllib.parse import urlsplit


def secure_link(value: str, *, origin: bool = False) -> bool:
    if not value or any(char.isspace() or ord(char) < 32 or char == "\\" for char in value):
        return False
    try:
        parts = urlsplit(value)
        valid = (
            parts.scheme == "https"
            and bool(parts.hostname)
            and parts.username is None
            and parts.password is None
            and parts.port != 0
        )
    except ValueError:
        return False
    if origin:
        return valid and not parts.path and not parts.query and not parts.fragment and parts.netloc.isascii()
    return valid
