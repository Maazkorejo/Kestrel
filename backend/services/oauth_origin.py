# FIXES: oauth.py (line 23), oauth.py (line 185)
#   Origin validation accepted any base URL starting with "http://localhost"
#   or "http://127.0.0.1" as a string PREFIX, so "http://localhost.attacker.example"
#   passed the check. Callback origin was also derived from the request Host
#   header unless overridden, letting a spoofed Host header influence it.
#
# WIRE-IN:
#   Replace prefix-based checks (`origin.startswith("http://localhost")`) with
#   validate_origin() below, and set CALLBACK_ORIGIN from fixed server config
#   (env var / settings file), never from request.headers["host"].

from __future__ import annotations

from urllib.parse import urlparse

_ALLOWED_HOSTS = {"localhost", "127.0.0.1"}


def validate_origin(origin: str, allowed_ports: set[int] | None = None) -> bool:
    """THE FIX: parse the URL and compare the exact hostname, not a string
    prefix. 'localhost.attacker.example' has hostname
    'localhost.attacker.example', which is NOT in _ALLOWED_HOSTS — whereas
    the old `startswith("http://localhost")` check matched it.
    """
    try:
        parsed = urlparse(origin)
    except ValueError:
        return False

    if parsed.hostname not in _ALLOWED_HOSTS:
        return False

    if allowed_ports is not None and parsed.port not in allowed_ports:
        return False

    return True


def get_callback_origin(configured_origin: str, request_host_header: str | None = None) -> str:
    """THE FIX: the callback origin comes from fixed server configuration,
    never from the request's Host header (which is attacker-controlled).
    `request_host_header` is accepted as a parameter only to make the
    "we deliberately ignore this" explicit at call sites during review.
    """
    del request_host_header  # explicitly unused — origin must come from config
    return configured_origin


if __name__ == "__main__":
    assert validate_origin("http://localhost:3000") is True
    assert validate_origin("http://127.0.0.1:8080") is True
    assert validate_origin("http://localhost.attacker.example") is False
    assert validate_origin("http://evil.com") is False
    print("OK: oauth_origin.py self-test passed")
