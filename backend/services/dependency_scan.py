# FIXES: batch_scanner.py (line 21)
#   Dependency findings rely on a small static CVE list, recognizing only
#   pinned requirements.txt versions, with no package.json coverage — despite
#   the scanner describing broader support.
#
# WIRE-IN:
#   Option A (fast, honest): use `get_scan_scope_disclaimer()` to make the API
#   response and docs accurately state "Python (requirements.txt) only" until
#   package.json support is built.
#   Option B (real fix): wire in an actual vulnerability DB lookup (OSV.dev's
#   free API is a good fit) instead of a small static list, covering both
#   PyPI and npm ecosystems. Sketch below.

from __future__ import annotations

import re
from dataclasses import dataclass

import httpx


def get_scan_scope_disclaimer() -> dict:
    """THE FIX (short-term): report honestly what's covered, rather than
    implying full SBOM-equivalent coverage.
    """
    return {
        "covered_manifests": ["requirements.txt"],
        "not_covered": ["package.json", "package-lock.json", "yarn.lock", "Pipfile.lock", "poetry.lock"],
        "note": (
            "Dependency vulnerability scanning currently covers pinned "
            "Python dependencies in requirements.txt only. This is not a "
            "complete software bill of materials (SBOM) or a full "
            "vulnerability assessment of all project dependencies."
        ),
    }


@dataclass
class DependencyVulnerability:
    package: str
    version: str
    vuln_id: str
    summary: str
    severity: str | None


def parse_requirements_txt(content: str) -> list[tuple[str, str]]:
    deps = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        match = re.match(r"^([A-Za-z0-9_.\-]+)==([A-Za-z0-9_.\-]+)", line)
        if match:
            deps.append((match.group(1), match.group(2)))
    return deps


def parse_package_json(content: str) -> list[tuple[str, str]]:
    """THE FIX for the package.json gap: actually parse it, rather than
    claiming support without implementing it.
    """
    import json

    data = json.loads(content)
    deps = []
    for section in ("dependencies", "devDependencies"):
        for name, version_spec in data.get(section, {}).items():
            # Strip common range prefixes (^, ~, >=) for a best-effort pinned
            # version lookup — exact resolution would require reading the
            # lockfile, which is a further improvement beyond this fix.
            version = re.sub(r"^[\^~>=<]+", "", version_spec)
            deps.append((name, version))
    return deps


def check_vulnerabilities_via_osv(ecosystem: str, package: str, version: str) -> list[DependencyVulnerability]:
    """Real vulnerability lookup against OSV.dev's free API, replacing the
    small static CVE list. Covers PyPI, npm, and many other ecosystems
    through one consistent interface.
    """
    try:
        response = httpx.post(
            "https://api.osv.dev/v1/query",
            json={"package": {"name": package, "ecosystem": ecosystem}, "version": version},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError:
        return []  # fail open on lookup errors (don't block scanning on network issues) but log in real impl

    results = []
    for vuln in data.get("vulns", []):
        results.append(
            DependencyVulnerability(
                package=package,
                version=version,
                vuln_id=vuln.get("id", "unknown"),
                summary=vuln.get("summary", ""),
                severity=(vuln.get("database_specific") or {}).get("severity"),
            )
        )
    return results


def scan_dependencies(requirements_txt: str | None = None, package_json: str | None = None) -> dict:
    findings = []
    scopes_covered = []

    if requirements_txt is not None:
        scopes_covered.append("requirements.txt")
        for name, version in parse_requirements_txt(requirements_txt):
            findings.extend(check_vulnerabilities_via_osv("PyPI", name, version))

    if package_json is not None:
        scopes_covered.append("package.json")
        for name, version in parse_package_json(package_json):
            findings.extend(check_vulnerabilities_via_osv("npm", name, version))

    return {
        "findings": findings,
        "scopes_covered": scopes_covered,
        "note": "Lockfiles (package-lock.json, poetry.lock, etc.) are not yet parsed; "
                "version ranges in package.json are resolved best-effort.",
    }


if __name__ == "__main__":
    reqs = "flask==0.12.2\n# a comment\nrequests==2.6.0\n"
    deps = parse_requirements_txt(reqs)
    assert ("flask", "0.12.2") in deps
    assert ("requests", "2.6.0") in deps
    print("OK: requirements.txt parsing works:", deps)

    pkg_json = '{"dependencies": {"lodash": "^4.17.15"}, "devDependencies": {"jest": "~29.0.0"}}'
    npm_deps = parse_package_json(pkg_json)
    assert ("lodash", "4.17.15") in npm_deps
    assert ("jest", "29.0.0") in npm_deps
    print("OK: package.json parsing works (previously unimplemented):", npm_deps)

    print("OK: dependency_scan.py self-test passed")
