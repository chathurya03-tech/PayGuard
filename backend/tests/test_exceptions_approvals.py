"""Tests for exception review, approval restrictions, overrides, and rejections."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _create_flagged_invoice(client: TestClient, headers: dict[str, str]):
    v = client.post("/api/v1/vendors", headers=headers, json={"name": "Flagged Vendor"}).json()["data"]
    po = client.post(
        "/api/v1/purchase-orders",
        headers=headers,
        json={
            "vendor_id": v["id"],
            "order_date": "2026-01-01",
            "items": [{"line_no": 1, "description": "Item A", "ordered_quantity": "10", "unit_price": "100.00"}],
        },
    ).json()["data"]
    po_item_id = po["items"][0]["id"]
    client.post(
        "/api/v1/goods-receipts",
        headers=headers,
        json={
            "po_id": po["id"],
            "receipt_date": "2026-01-02",
            "items": [{"po_item_id": po_item_id, "received_quantity": "8"}],
        },
    )
    inv = client.post(
        "/api/v1/invoices",
        headers=headers,
        json={
            "invoice_number": "INV-FLAG-1",
            "vendor_id": v["id"],
            "po_id": po["id"],
            "invoice_date": "2026-01-03",
            "subtotal": "1000.00",
            "tax_amount": "0.00",
            "total_amount": "1000.00",
            "items": [
                {
                    "line_no": 1,
                    "po_item_id": po_item_id,
                    "description": "Item A",
                    "quantity": "10",
                    "unit_price": "100.00",
                    "line_total": "1000.00",
                }
            ],
        },
    ).json()["data"]
    return inv


def test_approval_blocked_until_override_or_review(client: TestClient, analyst_headers, approver_headers):
    detail = _create_flagged_invoice(client, analyst_headers)
    inv_id = detail["invoice"]["id"]

    # Analyst cannot approve
    r_analyst = client.post(f"/api/v1/invoices/{inv_id}/approve", headers=analyst_headers, json={})
    assert r_analyst.status_code == 403

    # Approver blocked without override
    r_blocked = client.post(f"/api/v1/invoices/{inv_id}/approve", headers=approver_headers, json={"override": False})
    assert r_blocked.status_code == 409
    assert r_blocked.json()["error"]["code"] == "APPROVAL_BLOCKED"

    # Approver can override with >= 20 char reason
    r_override = client.post(
        f"/api/v1/invoices/{inv_id}/approve",
        headers=approver_headers,
        json={"override": True, "override_reason": "Vendor confirmed remaining 2 units in transit via air."},
    )
    assert r_override.status_code == 200
    assert r_override.json()["data"]["invoice"]["status"] == "APPROVED"


def test_reject_invoice_requires_reason(client: TestClient, analyst_headers, approver_headers):
    detail = _create_flagged_invoice(client, analyst_headers)
    inv_id = detail["invoice"]["id"]

    r_short = client.post(f"/api/v1/invoices/{inv_id}/reject", headers=approver_headers, json={"reason": "bad"})
    assert r_short.status_code == 422

    r_ok = client.post(
        f"/api/v1/invoices/{inv_id}/reject",
        headers=approver_headers,
        json={"reason": "Invoice billed 10 units when only 8 were delivered."},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["data"]["invoice"]["status"] == "REJECTED"
