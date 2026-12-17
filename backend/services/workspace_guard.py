# FIXES: workspace.py (line 22), workspace.py (line 34) — arbitrary absolute
#        paths accepted for workspace root and file-open without verifying a
#        native file-picker grant.
#        workspace.py (line 102) — build_tree follows symlinks outside the
#        selected root without resolving/validating each entry.
#
# WIRE-IN:
#   1. Maintain a per-session (or per-app-instance) allowlist of roots the
#      user has actually granted via the native file picker — store this
#      server-side when the picker dialog returns a path, not just client-side.
#   2. Replace direct path usage in workspace.py with WorkspaceGuard.resolve_safe_path()
#      for every incoming path (root selection, file open, tree walk, search/replace).
#   3. Replace your build_tree()'s recursion with the symlink-safe version shown here.

from __future__ import annotations

import os
from pathlib import Path


class PathTraversalError(Exception):
    pass


class WorkspaceGuard:
    def __init__(self):
        # In practice this should be persisted per-session (DB or in-memory
        # dict keyed by session_id), populated only when the native file
        # picker actually grants a directory — not from arbitrary API input.
        self._granted_roots: set[Path] = set()

    def grant_root(self, path: str) -> None:
        """Call this ONLY from the code path triggered by a real native
        file-picker selection, never from a generic 'set workspace root' API
        call that just takes a string from the request body.
        """
        self._granted_roots.add(Path(path).resolve())

    def resolve_safe_path(self, requested_path: str) -> Path:
        """THE FIX: resolve the requested path fully (following any symlinks
        in the path itself) and verify it is a descendant of one of the
        granted roots, using Path.is_relative_to (Python 3.9+) rather than a
        naive string-prefix check (which `is_relative_to` itself avoids the
        classic '/workspace-evil' vs '/workspace' prefix bug).
        """
        resolved = Path(requested_path).resolve()

        for root in self._granted_roots:
            if resolved.is_relative_to(root):
                return resolved

        raise PathTraversalError(
            f"Path {requested_path!r} is not inside any granted workspace root"
        )

    def build_tree_safe(self, root: str, _depth: int = 0, _max_depth: int = 50) -> dict:
        """THE FIX for issue #14 (symlink traversal): every directory entry is
        resolved and checked against the root BEFORE recursing into it or
        reporting its metadata. A symlink pointing outside the root is
        reported as a flagged leaf, never followed.
        """
        root_path = self.resolve_safe_path(root)
        return self._walk(root_path, root_path, _depth, _max_depth)

    def _walk(self, node: Path, root: Path, depth: int, max_depth: int) -> dict:
        if depth > max_depth:
            return {"name": node.name, "type": "truncated_depth_limit"}

        try:
            resolved_node = node.resolve()
        except OSError:
            return {"name": node.name, "type": "unreadable"}

        if not resolved_node.is_relative_to(root):
            # Entry (likely a symlink) escapes the workspace root — report
            # its existence but do not recurse or expose further metadata.
            return {"name": node.name, "type": "symlink_outside_root", "blocked": True}

        if node.is_dir() and not node.is_symlink():
            children = []
            try:
                for entry in sorted(node.iterdir()):
                    children.append(self._walk(entry, root, depth + 1, max_depth))
            except PermissionError:
                return {"name": node.name, "type": "unreadable"}
            return {"name": node.name, "type": "directory", "children": children}

        if node.is_symlink():
            # Symlink that resolves inside the root is fine to show, but we
            # still don't recurse through it to avoid symlink cycles.
            return {"name": node.name, "type": "symlink", "target_inside_root": True}

        return {"name": node.name, "type": "file"}


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "workspace"
        root.mkdir()
        (root / "inside.txt").write_text("ok")

        outside = Path(tmp) / "secret.txt"
        outside.write_text("should not be exposed")

        # Create a symlink inside workspace pointing outside it
        (root / "escape_link").symlink_to(outside)

        guard = WorkspaceGuard()
        guard.grant_root(str(root))

        tree = guard.build_tree_safe(str(root))
        link_entry = next(c for c in tree["children"] if c["name"] == "escape_link")
        assert link_entry["type"] == "symlink_outside_root"
        assert link_entry["blocked"] is True
        print("OK: symlink escape correctly blocked:", link_entry)

        try:
            guard.resolve_safe_path(str(outside))
            raise AssertionError("Should have rejected path outside granted root")
        except PathTraversalError as e:
            print("Correctly rejected out-of-root path:", e)

        print("OK: workspace_guard.py self-test passed")
