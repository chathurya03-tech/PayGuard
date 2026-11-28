"""Tests for authentication and vendor management."""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_login_and_me(client: TestClient, approver_user):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "approver@test.dev", "password": "TestPass123!"},
    )
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert body["user"]["role"] == "approver"
    token = body["access_token"]

    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["data"]["email"] == "approver@test.dev"


def test_unauthenticated_rejected(client: TestClient):
    resp = client.get("/api/v1/vendors")
    assert resp.status_code == 401


def test_vendor_crud_and_stats(client: TestClient, analyst_headers):
    create_resp = client.post(
        "/api/v1/vendors",
        headers=analyst_headers,
        json={
            "name": "Acme Supplies",
            "email": "billing@acme.in",
            "tax_id": "29AABCA1234F1Z5",
        },
    )
    assert create_resp.status_code == 201
    vendor_id = create_resp.json()["data"]["id"]

    list_resp = client.get("/api/v1/vendors?search=Acme", headers=analyst_headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["meta"]["total"] == 1

    patch_resp = client.patch(
        f"/api/v1/vendors/{vendor_id}",
        headers=analyst_headers,
        json={"phone": "+91-80-1111-2222"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["data"]["phone"] == "+91-80-1111-2222"

    stats_resp = client.get(f"/api/v1/vendors/{vendor_id}/stats", headers=analyst_headers)
    assert stats_resp.status_code == 200
    assert stats_resp.json()["data"]["invoice_count"] == 0
