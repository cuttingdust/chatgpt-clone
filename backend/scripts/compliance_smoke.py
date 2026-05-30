"""Compliance export/delete smoke (Phase 6.4)."""

from __future__ import annotations

import sys
import uuid

import httpx

BASE = "http://localhost:8000"
EMAIL = f"compliance-smoke-{uuid.uuid4().hex[:8]}@example.com"
PASSWORD = "Compliance@123456"


def main() -> int:
    with httpx.Client(base_url=BASE, timeout=60.0) as client:
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": EMAIL, "password": PASSWORD},
        )
        if reg.status_code != 201:
            print(f"FAIL: register {reg.status_code} {reg.text}")
            return 1
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        export = client.get("/api/v1/me/export", headers=headers)
        if export.status_code != 200:
            print(f"FAIL: export {export.status_code} {export.text}")
            return 1
        data = export.json()
        if data.get("user", {}).get("email") != EMAIL:
            print("FAIL: export email mismatch")
            return 1
        print(f"OK: export schema={data.get('schema_version')} conversations={len(data.get('conversations', []))}")

        delete = client.request(
            "DELETE",
            "/api/v1/me/account",
            headers=headers,
            json={"confirm": True},
        )
        if delete.status_code != 204:
            print(f"FAIL: delete {delete.status_code} {delete.text}")
            return 1
        print("OK: account deleted")

        me = client.get("/api/v1/auth/me", headers=headers)
        if me.status_code != 401:
            print(f"FAIL: expected 401 after delete, got {me.status_code}")
            return 1
        print("OK: token invalid after delete")

    print("OK: compliance-smoke passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
