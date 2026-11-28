"""Tests for PO creation, partial GRNs, and over-receipt transaction rollback."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _create_vendor_and_po(client: TestClient, headers: dict[str, str], qty: str = "100"):
    v = client.post("/api/v1/vendors", headers=headers, json={"name": "Test Vendor"}).json()["data"]
    po = client.post(
        "/api/v1/purchase-orders",
        headers=headers,
        json={
            "vendor_id": v["id"],
            "order_date": "2026-01-10",
            "items": [
                {
                    "line_no": 1,
                    "description": "4K Monitor",
                    "ordered_quantity": qty,
                    "unit_price": "10000.00",
                }
            ],
        },
    ).json()["data"]
    return v, po


def test_partial_grns_and_over_receipt_rejected(client: TestClient, analyst_headers):
    _, po = _create_vendor_and_po(client, analyst_headers, qty="100")
    po_item_id = po["items"][0]["id"]

    grn1 = client.post(
        "/api/v1/goods-receipts",
        headers=analyst_headers,
        json={
            "po_id": po["id"],
            "receipt_date": "2026-01-12",
            "items": [{"po_item_id": po_item_id, "received_quantity": "60"}],
        },
    )
    assert grn1.status_code == 201

    po_after_1 = client.get(f"/api/v1/purchase-orders/{po['id']}", headers=analyst_headers).json()["data"]
    assert po_after_1["status"] == "PARTIALLY_RECEIVED"

    # Attempt over-receipt (60 + 50 > 100)
    grn_over = client.post(
        "/api/v1/goods-receipts",
        headers=analyst_headers,
        json={
            "po_id": po["id"],
            "receipt_date": "2026-01-13",
            "items": [{"po_item_id": po_item_id, "received_quantity": "50"}],
        },
    )
    assert grn_over.status_code == 422
    assert grn_over.json()["error"]["code"] == "OVER_RECEIPT"

    # Valid remaining receipt (60 + 40 = 100)
    grn2 = client.post(
        "/api/v1/goods-receipts",
        headers=analyst_headers,
        json={
            "po_id": po["id"],
            "receipt_date": "2026-01-14",
            "items": [{"po_item_id": po_item_id, "received_quantity": "40"}],
        },
    )
    assert grn2.status_code == 201

    po_after_2 = client.get(f"/api/v1/purchase-orders/{po['id']}", headers=analyst_headers).json()["data"]
    assert po_after_2["status"] == "FULLY_RECEIVED"
