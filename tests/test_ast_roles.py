"""
Test AST Architectural Roles and Exploit-DB Terminal Command.
"""
from tests.test_kestrel_core import client

def test_features():
    # 1. Test terminal edb command
    res = client.post("/api/terminal/exec", json={"command": "edb log4j"})
    assert res.status_code == 200
    data = res.json()
    print("EDB Terminal Output:")
    print(data["output"])

    # 2. Test AST static scan for architectural roles
    sample_code = """import sqlite3
def login(username, password):
    query = f"SELECT * FROM users WHERE u = '{username}'"
    conn = sqlite3.connect('db.db')
    cursor = conn.cursor()
    cursor.execute(query)
"""
    res2 = client.post("/api/scan/static", json={"code": sample_code, "filename": "auth.py", "language": "python"})
    assert res2.status_code == 200
    scan_res = res2.json()
    print(f"Scan findings count: {scan_res['total_findings']}")
    for f in scan_res["findings"]:
        print(f" -> [{f.get('architectural_role')}] Ln {f['line_start']}: {f['title']} (in func: {f.get('enclosing_function')})")

if __name__ == "__main__":
    test_features()
