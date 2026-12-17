# FIXES: settings.py (line 53), ai_remediation.py (line 40)
#   `ollama_url` is user-configurable and used directly for outbound HTTP
#   requests, creating an SSRF path to internal/local services (including
#   cloud metadata endpoints) when local AI mode is enabled.
#
# WIRE-IN:
#   1. Call validate_ollama_url() when the setting is SAVED (reject bad input early).
#   2. ALSO call it again immediately before each outbound request in
#      ai_remediation.py — never trust that "it was valid when saved" still
#      holds (DNS rebinding, settings race, etc.).
#   3. Use the safe_request() wrapper for the actual outbound call, which
#      disables redirect-following and re-validates the final resolved IP.

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

# Loopback is always allowed (the default, expected use case: local Ollama).
_ALLOWED_HOSTNAMES = {"localhost", "127.0.0.1", "::1"}

# Explicitly blocked even if someone widens the allowlist later — cloud
# metadata services are the classic SSRF target.
_BLOCKED_IPS = {
    "169.254.169.254",   # AWS/GCP/Azure metadata
    "fd00:ec2::254",     # AWS IPv6 metadata
}


class SSRFValidationError(Exception):
    pass


def validate_ollama_url(url: str, allow_private_network: bool = False) -> None:
    """Raise SSRFValidationError if the URL is not an acceptable Ollama target.

    allow_private_network: only set True if the user has EXPLICITLY opted in
    to "remote Ollama on my private network" with a clear warning shown in
    the UI — never make this the default.
    """
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise SSRFValidationError(f"Unsupported scheme: {parsed.scheme!r}")

    hostname = parsed.hostname
    if hostname is None:
        raise SSRFValidationError("URL has no hostname")

    if hostname in _ALLOWED_HOSTNAMES:
        return  # loopback — always fine

    # Resolve and check the actual IP, not just the hostname string — this
    # catches both literal IPs and DNS names that resolve to blocked ranges.
    try:
        resolved_ip = socket.gethostbyname(hostname)
    except socket.gaierror as e:
        raise SSRFValidationError(f"Could not resolve hostname {hostname!r}: {e}")

    if resolved_ip in _BLOCKED_IPS:
        raise SSRFValidationError(f"Target resolves to a blocked metadata address: {resolved_ip}")

    ip_obj = ipaddress.ip_address(resolved_ip)
    if ip_obj.is_loopback:
        return

    if ip_obj.is_private or ip_obj.is_link_local:
        if allow_private_network:
            return
        raise SSRFValidationError(
            f"Target {hostname} resolves to a private address ({resolved_ip}); "
            "remote/private-network Ollama must be explicitly enabled."
        )

    # Public internet address — Ollama is not meant to be reached over the
    # public internet in this flow; reject by default.
    raise SSRFValidationError(f"Target {hostname} ({resolved_ip}) is a public address; not allowed.")


def safe_request(url: str, *, allow_private_network: bool = False, **kwargs) -> httpx.Response:
    """Wrapper that re-validates immediately before the request and disables
    redirect-following (a validated URL could still redirect to a blocked
    target).
    """
    validate_ollama_url(url, allow_private_network=allow_private_network)
    with httpx.Client(follow_redirects=False) as client:
        response = client.request(kwargs.pop("method", "POST"), url, **kwargs)
        if response.is_redirect:
            raise SSRFValidationError(
                f"Server attempted a redirect to {response.headers.get('location')}; refusing to follow."
            )
        return response


if __name__ == "__main__":
    # Self-tests
    validate_ollama_url("http://localhost:11434")  # should pass
    validate_ollama_url("http://127.0.0.1:11434")   # should pass

    for bad_url in [
        "http://169.254.169.254/latest/meta-data/",
        "http://example.com",
    ]:
        try:
            validate_ollama_url(bad_url)
            raise AssertionError(f"Should have rejected {bad_url}")
        except SSRFValidationError as e:
            print(f"Correctly rejected {bad_url}: {e}")

    print("OK: ssrf_guard.py self-test passed")
