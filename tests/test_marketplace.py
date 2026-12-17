"""
Test live Open VSX Marketplace API and Terminal integration.
"""
from tests.test_kestrel_core import client

def test_marketplace():
    # 1. Search extensions
    res = client.get("/api/extensions/search?q=snyk")
    assert res.status_code == 200
    data = res.json()
    results = data.get("results", [])
    print(f"Marketplace query returned {len(results)} results:")
    for ext in results[:3]:
        print(" ->", ext["id"], "|", ext["name"], "| v" + ext["version"])

    # 2. Install extension
    res = client.post("/api/extensions/install", json={"id": "snyk-security.snyk-vulnerability-scanner", "name": "Snyk Security"})
    assert res.status_code == 200
    print("Install Result:", res.text)

    # 3. Terminal ext list command
    res = client.post("/api/terminal/exec", json={"command": "ext list"})
    assert res.status_code == 200
    cmd_out = res.json()
    print("Terminal 'ext list' output:")
    print(cmd_out.get("output", ""))
    print(cmd_out["output"])

if __name__ == "__main__":
    test_marketplace()
