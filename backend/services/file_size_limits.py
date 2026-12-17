# FIXES: project_search.py (line 60), project_search.py (line 162) — search/replace
#        reads every eligible file fully, with no size cap, risking memory
#        exhaustion and worker blocking on large files.
#        batch_scanner.py (line 157) — same issue for batch workspace scanning.
#
# WIRE-IN:
#   Wrap every raw file read in your project_search.py and batch_scanner.py
#   with `read_file_bounded()` below instead of calling `.read_text()` /
#   `open().read()` directly. Oversized files are skipped with a clear
#   "skipped_too_large" result rather than silently consuming memory.

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

MAX_READABLE_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB — tune per deployment


class FileTooLargeError(Exception):
    def __init__(self, path: Path, size: int, limit: int):
        self.path = path
        self.size = size
        self.limit = limit
        super().__init__(f"{path} is {size} bytes, exceeds limit of {limit} bytes")


@dataclass
class BoundedReadResult:
    content: str | None
    skipped: bool
    reason: str | None = None


def read_file_bounded(path: Path, max_bytes: int = MAX_READABLE_FILE_BYTES) -> BoundedReadResult:
    """THE FIX: check size BEFORE reading, so we never load an oversized file
    into memory at all (not even partially) — this is the key difference
    from "read then truncate", which still pays the memory cost of the full
    read in many implementations.
    """
    try:
        size = path.stat().st_size
    except OSError as e:
        return BoundedReadResult(content=None, skipped=True, reason=f"stat failed: {e}")

    if size > max_bytes:
        return BoundedReadResult(
            content=None,
            skipped=True,
            reason=f"file is {size} bytes, exceeds {max_bytes} byte limit",
        )

    try:
        content = path.read_text(errors="replace")
    except OSError as e:
        return BoundedReadResult(content=None, skipped=True, reason=f"read failed: {e}")

    return BoundedReadResult(content=content, skipped=False)


def search_replace_file_safe(path: Path, pattern: str, replacement: str, max_bytes: int = MAX_READABLE_FILE_BYTES) -> bool:
    """Example of wiring the bounded read into a search/replace operation —
    adapt to your actual project_search.py logic (regex vs literal, dry-run
    mode, etc.) but keep the size check as the first step.
    """
    result = read_file_bounded(path, max_bytes)
    if result.skipped:
        return False  # caller should report this file as skipped, not silently drop it

    import re
    new_content = re.sub(pattern, replacement, result.content)
    if new_content != result.content:
        path.write_text(new_content)
        return True
    return False


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        small = Path(tmp) / "small.txt"
        small.write_text("hello world")

        large = Path(tmp) / "large.txt"
        large.write_bytes(b"x" * (10 * 1024 * 1024))  # 10 MiB

        small_result = read_file_bounded(small, max_bytes=5 * 1024 * 1024)
        assert not small_result.skipped
        assert small_result.content == "hello world"

        large_result = read_file_bounded(large, max_bytes=5 * 1024 * 1024)
        assert large_result.skipped
        print("Correctly skipped oversized file:", large_result.reason)

        print("OK: file_size_limits.py self-test passed")
