"""Exhaustive unit tests for pure reconciliation rules (no DB required)."""
from __future__ import annotations

from decimal import Decimal

from app.reconciliation.facts import HeaderFacts, LineFact, ReconciliationSettingsSnapshot
from app.reconciliation.rules import evaluate_reconciliation


def _settings(**kwargs) -> ReconciliationSettingsSnapshot:
    defaults = dict(
        price_tolerance_pct=Decimal("1.000"),
        price_tolerance_abs=Decimal("0"),
        qty_tolerance_units=Decimal("0"),
        amount_tolerance=Decimal("0.01"),
        duplicate_window_days=7,
    )
    defaults.update(kwargs)
    return ReconciliationSettingsSnapshot(**defaults)


def _header(**kwargs) -> HeaderFacts:
    defaults = dict(
        invoice_id=1,
        invoice_number="INV-102",
        invoice_number_normalized="INV102",
        invoice_vendor_id=1,
        po_id=1,
        po_number="PO-2026-0001",
        po_vendor_id=1,
        po_status="PARTIALLY_RECEIVED",
        subtotal=Decimal("1050000.00"),
        tax_amount=Decimal("189000.00"),
        total_amount=Decimal("1239000.00"),
        duplicate_of_invoice_id=None,
        duplicate_rule=None,
    )
    defaults.update(kwargs)
    return HeaderFacts(**defaults)


def _line(**kwargs) -> LineFact:
    defaults = dict(
        invoice_item_id=11,
        line_no=1,
        description="24-inch LED Monitor",
        po_item_id=101,
        item_po_id=1,
        quantity=Decimal("100.000"),
        unit_price=Decimal("10500.0000"),
        line_total=Decimal("1050000.00"),
        ordered_quantity=Decimal("100.000"),
        po_unit_price=Decimal("10000.0000"),
        received_qty=Decimal("95.000"),
        prior_invoiced_qty=Decimal("0.000"),
    )
    defaults.update(kwargs)
    return LineFact(**defaults)


def test_inv_102_monitor_example():
    out = evaluate_reconciliation(_header(), [_line()], _settings())
    assert out.result_status == "FLAGGED"
    assert out.critical_count == 2
    assert out.warning_count == 0
    assert out.total_discrepancy_amount == Decimal("100000.00")

    by_kind = {d.kind: d for d in out.discrepancies}
    assert by_kind["QTY_NOT_RECEIVED"].amount_impact == Decimal("52500.00")
    assert by_kind["PRICE_MISMATCH"].amount_impact == Decimal("47500.00")
    assert by_kind["PRICE_MISMATCH"].severity == "CRITICAL"

    lr = out.line_results[0]
    assert lr.expected_line_total == Decimal("950000.00")
    assert lr.variance_amount == Decimal("100000.00")
    assert lr.line_status == "DISCREPANCY"


def test_within_price_tolerance():
    h = _header(subtotal=Decimal("24160.00"), tax_amount=Decimal("4348.80"), total_amount=Decimal("28508.80"))
    ln = _line(
        quantity=Decimal("200"),
        unit_price=Decimal("120.8000"),
        line_total=Decimal("24160.00"),
        ordered_quantity=Decimal("300"),
        po_unit_price=Decimal("120.0000"),
        received_qty=Decimal("300"),
    )
    out = evaluate_reconciliation(h, [ln], _settings())
    assert out.result_status == "MATCHED"
    assert out.line_results[0].line_status == "WITHIN_TOLERANCE"


def test_underbilling_is_warning():
    h = _header(subtotal=Decimal("9000.00"), tax_amount=Decimal("0.00"), total_amount=Decimal("9000.00"))
    ln = _line(
        quantity=Decimal("10"),
        unit_price=Decimal("900.0000"),
        line_total=Decimal("9000.00"),
        ordered_quantity=Decimal("10"),
        po_unit_price=Decimal("1000.0000"),
        received_qty=Decimal("10"),
    )
    out = evaluate_reconciliation(h, [ln], _settings())
    assert out.result_status == "FLAGGED"
    assert out.warning_count == 1
    assert out.discrepancies[0].kind == "PRICE_MISMATCH"
    assert out.discrepancies[0].severity == "WARNING"
    assert out.discrepancies[0].amount_impact == Decimal("0.00")


def test_duplicate_number_skips_line_qty_price_rules():
    h = _header(duplicate_of_invoice_id=99, duplicate_rule="NUMBER")
    out = evaluate_reconciliation(h, [_line()], _settings())
    kinds = {d.kind for d in out.discrepancies}
    assert "DUPLICATE_INVOICE" in kinds
    assert "QTY_NOT_RECEIVED" not in kinds
    assert "PRICE_MISMATCH" not in kinds
    assert out.line_results[0].line_status == "SKIPPED"


def test_over_ordered_and_not_received_partitioning():
    h = _header(subtotal=Decimal("12000.00"), tax_amount=Decimal("0.00"), total_amount=Decimal("12000.00"))
    ln = _line(
        quantity=Decimal("12"),
        unit_price=Decimal("1000.0000"),
        line_total=Decimal("12000.00"),
        ordered_quantity=Decimal("10"),
        po_unit_price=Decimal("1000.0000"),
        received_qty=Decimal("8"),
        prior_invoiced_qty=Decimal("0"),
    )
    out = evaluate_reconciliation(h, [ln], _settings())
    by_kind = {d.kind: d for d in out.discrepancies}
    assert by_kind["QTY_NOT_RECEIVED"].amount_impact == Decimal("2000.00")
    assert by_kind["QTY_OVER_ORDERED"].amount_impact == Decimal("2000.00")


def test_line_and_invoice_total_mismatch():
    h = _header(subtotal=Decimal("79200.00"), tax_amount=Decimal("14256.00"), total_amount=Decimal("93456.00"))
    ln = _line(
        quantity=Decimal("120"),
        unit_price=Decimal("650.0000"),
        line_total=Decimal("79200.00"),
        ordered_quantity=Decimal("120"),
        po_unit_price=Decimal("650.0000"),
        received_qty=Decimal("120"),
    )
    out = evaluate_reconciliation(h, [ln], _settings())
    assert out.result_status == "FLAGGED"
    assert out.discrepancies[0].kind == "LINE_TOTAL_MISMATCH"
    assert out.discrepancies[0].amount_impact == Decimal("1200.00")
