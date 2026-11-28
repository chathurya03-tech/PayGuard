"""Verify every seeded invoice status and discrepancy matches Section 15."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Invoice
from app.repositories.invoices import get_latest_run
from app.seed.data import seed_database


def test_seed_expectations(db_session: Session):
    res = seed_database(db_session)
    assert res["status"] == "seeded"

    # Idempotency: second run skips cleanly
    res2 = seed_database(db_session)
    assert res2["status"] == "seeded"

    invs = {inv.invoice_number: inv for inv in db_session.scalars(select(Invoice)).all()}
    assert len(invs) == 15

    assert invs["INV-102"].status == "FLAGGED"
    r102 = get_latest_run(db_session, invs["INV-102"].id)
    assert {d.kind for d in r102.discrepancies} == {"QTY_NOT_RECEIVED", "PRICE_MISMATCH"}

    assert invs["INV-2201"].status == "APPROVED"
    assert invs["INV 2201"].status == "FLAGGED"
    assert invs["NOV-0415"].status == "APPROVED"
    assert invs["NOV-0430"].status == "MATCHED"
    assert invs["SIE-7781"].status == "FLAGGED"
    assert invs["GL-5501"].status == "MATCHED"
    assert invs["GL-5509"].status == "FLAGGED"
    assert invs["GL-5520"].status == "REJECTED"
    assert invs["BOS-3310"].status == "MATCHED"
    assert invs["INV-NOV-0999"].status == "FLAGGED"
    assert invs["SIE-7802"].status == "FLAGGED"
    assert invs["SIE-7790"].status == "MATCHED"
    assert invs["APX-0388"].status == "MATCHED"
    assert invs["APX-0399"].status == "PENDING"
