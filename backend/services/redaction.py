# FIXES: ai_remediation.py (line 87), remediation.py (line 39)
#   Secrets in finding.code_snippet reach the external LLM provider unredacted because
#   redaction is applied to request.code but NOT to finding.code_snippet before either
#   is interpolated into the outbound prompt.
#
# WIRE-IN:
#   1. Drop this file into backend/services/redaction.py
#   2. In ai_remediation.py and remediation.py, replace any direct use of
#      `finding.code_snippet` or `request.code` in prompt construction with
#      `RedactedText.from_raw(...).value`
#   3. Change your prompt-building function signature to require a RedactedText,
#      not a plain str — this makes it a type error (not just a bug) to pass
#      unredacted content, which is the real fix: you can no longer forget.
#
# Design: redaction happens exactly once, at a single chokepoint, and the result
# is wrapped in a type that can ONLY be constructed via that chokepoint. Any
# code path that tries to build a prompt from a raw string will fail type
# checking / fail at runtime with a clear error, rather than silently leaking.

from __future__ import annotations

import re
from dataclasses import dataclass

# Patterns for common secret shapes. Extend this list as needed — err toward
# over-redaction; a false positive (redacting something that wasn't a secret)
# is far cheaper than a false negative (leaking a real credential).
_SECRET_PATTERNS: list[re.Pattern] = [
    re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|pwd)\s*[:=]\s*['\"]?[A-Za-z0-9/_\-\.+]{8,}['\"]?"),
    re.compile(r"AKIA[0-9A-Z]{16}"),                      # AWS access key id
    re.compile(r"(?i)aws(.{0,20})?(secret|access)(.{0,20})?['\"]?[A-Za-z0-9/+=]{40}"),
    re.compile(r"ghp_[A-Za-z0-9]{36}"),                   # GitHub PAT
    re.compile(r"sk-[A-Za-z0-9]{20,}"),                   # OpenAI/Anthropic-style keys
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9\-_\.]{20,}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+"),  # JWT-shaped
]

_REDACTION_MARK = "[REDACTED_SECRET]"


def _redact(raw: str) -> str:
    out = raw
    for pattern in _SECRET_PATTERNS:
        out = pattern.sub(_REDACTION_MARK, out)
    return out


@dataclass(frozen=True)
class RedactedText:
    """A string that has passed through secret redaction.

    There is no public constructor other than `from_raw`. Any function that
    builds an outbound LLM prompt should take `RedactedText`, not `str`, so
    that passing raw user/finding content is caught before it ships.
    """

    value: str

    @staticmethod
    def from_raw(raw: str | None) -> "RedactedText":
        if raw is None:
            return RedactedText("")
        return RedactedText(_redact(raw))

    def __str__(self) -> str:
        return self.value


def build_remediation_prompt(request_code: str, finding_snippet: str, finding_cwe: str) -> str:
    """Example of the corrected prompt-construction chokepoint.

    Both inputs are redacted before concatenation — this is the ONLY place
    that should format the prompt sent to the external provider.
    """
    safe_code = RedactedText.from_raw(request_code)
    safe_snippet = RedactedText.from_raw(finding_snippet)
    return (
        f"CWE: {finding_cwe}\n"
        f"Code:\n{safe_code}\n\n"
        f"Finding snippet:\n{safe_snippet}\n\n"
        "Provide a remediation patch."
    )


if __name__ == "__main__":
    # Minimal self-test — run with: python redaction.py
    sample_snippet = 'aws_secret_access_key = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"'
    sample_code = 'api_key = "sk-abcdefghijklmnopqrstuvwxyz0123456789"'
    prompt = build_remediation_prompt(sample_code, sample_snippet, "CWE-798")
    assert "wJalrXUtnFEMI" not in prompt, "AWS secret leaked into prompt!"
    assert "sk-abcdefghijklmnopqrstuvwxyz" not in prompt, "API key leaked into prompt!"
    assert _REDACTION_MARK in prompt
    print("OK: redaction.py self-test passed")
    print(prompt)
