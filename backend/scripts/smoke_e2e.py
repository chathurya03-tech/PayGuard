"""End-to-end HTTP smoke script against a running LedgerPilot backend."""
from __future__ import annotations

import os
import sys

import httpx

BASE_URL = os.environ.get("LEDGERPILOT_API_URL", "http://localhost:8000/api/v1")


def main() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        # 1. Login as approver
        r = client.post("/auth/login", json={"email": "approver@ledgerpilot.demo", "password": "Approver#2026"})
        assert r.status_code == 200, f"Login failed: {r.text}"
        token = r.json()["data"]["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Fetch INV-102
        inv_list = client.get("/invoices?q=INV-102", headers=headers).json()["data"]
        assert len(inv_list) >= 1, "INV-102 not found"
        inv_id = inv_list[0]["id"]
        detail = client.get(f"/invoices/{inv_id}", headers=headers).json()["data"]
        assert detail["invoice"]["status"] == "FLAGGED"
        impacts = {d["kind"]: d["amount_impact"] for d in detail["discrepancies"]}
        assert impacts.get("QTY_NOT_RECEIVED") == "52500.00", f"Unexpected impacts: {impacts}"
        assert impacts.get("PRICE_MISMATCH") == "47500.00", f"Unexpected impacts: {impacts}"

        # 3. Attempt normal approve -> expect 409 APPROVAL_BLOCKED
        blk = client.post(f"/invoices/{inv_id}/approve", headers=headers, json={"override": False})
        assert blk.status_code == 409 and blk.json()["error"]["code"] == "APPROVAL_BLOCKED"

        # 4. Check dashboard summary
        dash = client.get("/dashboard/summary", headers=headers)
        assert dash.status_code == 200

        # 5. Assistant check (if configured)
        st = client.get("/assistant/status", headers=headers).json()["data"]
        if st["configured"]:
            conv = client.post("/assistant/conversations", headers=headers, json={"invoice_id": inv_id}).json()["data"]
            msg = client.post(
                f"/assistant/conversations/{conv['id']}/messages",
                headers=headers,
                json={"content": "Why was invoice INV-102 flagged?"},
            )
            assert msg.status_code == 200
            am = msg.json()["data"]["assistant_message"]
            tools = [t["tool"] for t in (am["tool_trace"] or [])]
            assert "get_invoice_discrepancies" in tools
            assert "52,500.00" in am["content"] or "52500.00" in am["content"]
            print("Smoke E2E passed (including live LLM assistant check).")
        else:
            print("Smoke E2E passed (LLM assistant not configured; AI step skipped).")


if __name__ == "__main__":
    main()
