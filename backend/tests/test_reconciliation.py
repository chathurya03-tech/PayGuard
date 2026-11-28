"""Tests for deterministic 3-way invoice reconciliation."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _setup_po_and_grn(client: TestClient, headers: dict[str, str], ordered: str, received: str, price: str):
    v = client.post("/api/v1/vendors", headers=headers, json={"name": "Apex Test"}).json()["data"]
    po = client.post(
        "/api/v1/purchase-orders",
        headers=headers,
        json={
            "vendor_id": v["id"],
            "order_date": "2026-01-01",
            "items": [
                {
                    "line_no": 1,
                    "description": "27-inch 4K IPS Monitor",
                    "ordered_quantity": ordered,
                    "unit_price": price,
                }
            ],
        },
    ).json()["data"]
    po_item_id = po["items"][0]["id"]
    client.post(
        "/api/v1/goods-receipts",
        headers=headers,
        json={
            "po_id": po["id"],
            "receipt_date": "2026-01-05",
            "items": [{"po_item_id": po_item_id, "received_quantity": received}],
        },
    )
    return v, po, po_item_id


def test_clean_three_way_match(client: TestClient, analyst_headers):
    v, po, po_item_id = _setup_po_and_grn(client, analyst_headers, "100", "100", "10000.00")
    inv_resp = client.post(
        "/api/v1/invoices",
        headers=analyst_headers,
        json={
            "invoice_number": "INV-CLEAN-1",
            "vendor_id": v["id"],
            "po_id": po["id"],
            "invoice_date": "2026-01-06",
            "subtotal": "1000000.00",
            "tax_amount": "0.00",
            "total_amount": "1000000.00",
            "items": [
                {
                    "line_no": 1,
                    "po_item_id": po_item_id,
                    "description": "27-inch 4K IPS Monitor",
                    "quantity": "100",
                    "unit_price": "10000.00",
                    "line_total": "1000000.00",
                }
            ],
        },
    )
    assert inv_resp.status_code == 201
    detail = inv_resp.json()["data"]
    assert detail["invoice"]["status"] == "MATCHED"
    assert len(detail["discrepancies"]) == 0


def test_qty_and_price_mismatch_flagged(client: TestClient, analyst_headers):
    v, po, po_item_id = _setup_po_and_grn(client, analyst_headers, "100", "95", "10000.00")
    inv_resp = client.post(
        "/api/v1/invoices",
        headers=analyst_headers,
        json={
            "invoice_number": "INV-102",
            "vendor_id": v["id"],
            "po_id": po["id"],
            "invoice_date": "2026-01-06",
            "subtotal": "1050000.00",
            "tax_amount": "0.00",
            "total_amount": "1050000.00",
            "items": [
                {
                    "line_no": 1,
                    "po_item_id": po_item_id,
                    "description": "27-inch 4K IPS Monitor",
                    "quantity": "100",
                    "unit_price": "10500.00",
                    "line_total": "1050000.00",
                }
            ],
        },
    )
    assert inv_resp.status_code == 201
    detail = inv_resp.json()["data"]
    assert detail["invoice"]["status"] == "FLAGGED"
    kinds = {d["kind"] for d in detail["discrepancies"]}
    assert "QTY_NOT_RECEIVED" in kinds
    assert "PRICE_MISMATCH" in kinds


def test_duplicate_invoice_detection(client: TestClient, analyst_headers):
    v, po, po_item_id = _setup_po_and_grn(client, analyst_headers, "100", "100", "1000.00")
    payload = {
        "invoice_number": "INV-DUP-1",
        "vendor_id": v["id"],
        "po_id": po["id"],
        "invoice_date": "2026-01-06",
        "subtotal": "50000.00",
        "tax_amount": "0.00",
        "total_amount": "50000.00",
        "items": [
            {
                "line_no": 1,
                "po_item_id": po_item_id,
                "description": "27-inch 4K IPS Monitor",
                "quantity": "50",
                "unit_price": "1000.00",
                "line_total": "50000.00",
            }
        ],
    }
    r1 = client.post("/api/v1/invoices", headers=analyst_headers, json=payload)
    assert r1.status_code == 201

    payload["invoice_number"] = "INV DUP 1"
    r2 = client.post("/api/v1/invoices", headers=analyst_headers, json=payload)
    assert r2.status_code == 201
    kinds = {d["kind"] for d in r2.json()["data"]["discrepancies"]}
    assert "DUPLICATE_INVOICE" in kinds
