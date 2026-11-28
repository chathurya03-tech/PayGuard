"""Pure deterministic three-way reconciliation rules (no DB access)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from app.reconciliation.facts import HeaderFacts, LineFact, ReconciliationSettingsSnapshot

TWO_DP = Decimal("0.01")
ZERO = Decimal("0.00")


def q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _clamp(val: Decimal, low: Decimal, high: Decimal) -> Decimal:
    return max(low, min(high, val))


def _fp(kind: str, invoice_item_id: Optional[int], expected: Optional[Decimal], actual: Optional[Decimal], related_id: Optional[int]) -> str:
    return f"{kind}|{invoice_item_id}|{expected}|{actual}|{related_id}"


@dataclass(frozen=True)
class EvaluatedDiscrepancy:
    invoice_item_id: Optional[int]
    po_item_id: Optional[int]
    kind: str
    severity: str
    expected_value: Optional[Decimal]
    actual_value: Optional[Decimal]
    amount_impact: Decimal
    message: str
    related_invoice_id: Optional[int]
    fingerprint: str


@dataclass(frozen=True)
class EvaluatedLineResult:
    invoice_item_id: int
    po_item_id: Optional[int]
    ordered_qty: Optional[Decimal]
    received_qty_to_date: Optional[Decimal]
    prior_invoiced_qty: Optional[Decimal]
    invoiced_qty: Decimal
    allowed_qty: Optional[Decimal]
    po_unit_price: Optional[Decimal]
    invoice_unit_price: Decimal
    expected_line_total: Optional[Decimal]
    invoice_line_total: Decimal
    variance_amount: Optional[Decimal]
    line_status: str


@dataclass(frozen=True)
class ReconciliationOutcome:
    result_status: str  # 'MATCHED' | 'FLAGGED'
    critical_count: int
    warning_count: int
    total_discrepancy_amount: Decimal
    line_results: list[EvaluatedLineResult]
    discrepancies: list[EvaluatedDiscrepancy]


def evaluate_reconciliation(
    header: HeaderFacts,
    lines: list[LineFact],
    settings: ReconciliationSettingsSnapshot,
) -> ReconciliationOutcome:
    """Evaluate all deterministic 3-way matching rules on pre-fetched facts."""
    discrepancies: list[EvaluatedDiscrepancy] = []
    line_results: list[EvaluatedLineResult] = []

    is_number_duplicate = header.duplicate_rule == "NUMBER"

    # 1. Header rules
    if header.po_status == "CANCELLED":
        discrepancies.append(
            EvaluatedDiscrepancy(
                invoice_item_id=None,
                po_item_id=None,
                kind="PO_CANCELLED",
                severity="CRITICAL",
                expected_value=None,
                actual_value=None,
                amount_impact=q2(header.total_amount),
                message=f"Purchase Order {header.po_number} is CANCELLED.",
                related_invoice_id=None,
                fingerprint=_fp("PO_CANCELLED", None, None, None, None),
            )
        )

    if header.invoice_vendor_id != header.po_vendor_id:
        discrepancies.append(
            EvaluatedDiscrepancy(
                invoice_item_id=None,
                po_item_id=None,
                kind="VENDOR_MISMATCH",
                severity="CRITICAL",
                expected_value=Decimal(header.po_vendor_id),
                actual_value=Decimal(header.invoice_vendor_id),
                amount_impact=ZERO,
                message=(
                    f"Invoice vendor ID ({header.invoice_vendor_id}) does not match "
                    f"PO {header.po_number} vendor ID ({header.po_vendor_id})."
                ),
                related_invoice_id=None,
                fingerprint=_fp("VENDOR_MISMATCH", None, Decimal(header.po_vendor_id), Decimal(header.invoice_vendor_id), None),
            )
        )

    if is_number_duplicate and header.duplicate_of_invoice_id is not None:
        discrepancies.append(
            EvaluatedDiscrepancy(
                invoice_item_id=None,
                po_item_id=None,
                kind="DUPLICATE_INVOICE",
                severity="CRITICAL",
                expected_value=Decimal(header.duplicate_of_invoice_id),
                actual_value=Decimal(header.invoice_id),
                amount_impact=q2(header.total_amount),
                message=(
                    f"Duplicate invoice number '{header.invoice_number}' matches earlier "
                    f"invoice #{header.duplicate_of_invoice_id}."
                ),
                related_invoice_id=header.duplicate_of_invoice_id,
                fingerprint=_fp("DUPLICATE_INVOICE", None, Decimal(header.duplicate_of_invoice_id), Decimal(header.invoice_id), header.duplicate_of_invoice_id),
            )
        )
    elif header.duplicate_rule == "CONTENT" and header.duplicate_of_invoice_id is not None:
        discrepancies.append(
            EvaluatedDiscrepancy(
                invoice_item_id=None,
                po_item_id=None,
                kind="POSSIBLE_DUPLICATE",
                severity="WARNING",
                expected_value=Decimal(header.duplicate_of_invoice_id),
                actual_value=Decimal(header.invoice_id),
                amount_impact=ZERO,
                message=(
                    f"Possible duplicate of invoice #{header.duplicate_of_invoice_id}: "
                    f"same vendor, PO {header.po_number}, and total {q2(header.total_amount)} "
                    f"within {settings.duplicate_window_days} days."
                ),
                related_invoice_id=header.duplicate_of_invoice_id,
                fingerprint=_fp("POSSIBLE_DUPLICATE", None, Decimal(header.duplicate_of_invoice_id), Decimal(header.invoice_id), header.duplicate_of_invoice_id),
            )
        )

    sum_line_totals = q2(sum((ln.line_total for ln in lines), ZERO))
    sub_diff = abs(header.subtotal - sum_line_totals)
    expected_grand = q2(header.subtotal + header.tax_amount)
    grand_diff = abs(header.total_amount - expected_grand)

    if sub_diff > settings.amount_tolerance or grand_diff > settings.amount_tolerance:
        impact = q2(max(sub_diff, grand_diff))
        if sub_diff > settings.amount_tolerance:
            exp_val, act_val = sum_line_totals, q2(header.subtotal)
            msg = f"Invoice subtotal ({act_val}) does not match sum of line totals ({exp_val})."
        else:
            exp_val, act_val = expected_grand, q2(header.total_amount)
            msg = f"Invoice total ({act_val}) does not equal subtotal + tax ({exp_val})."
        discrepancies.append(
            EvaluatedDiscrepancy(
                invoice_item_id=None,
                po_item_id=None,
                kind="INVOICE_TOTAL_MISMATCH",
                severity="CRITICAL",
                expected_value=exp_val,
                actual_value=act_val,
                amount_impact=impact,
                message=msg,
                related_invoice_id=None,
                fingerprint=_fp("INVOICE_TOTAL_MISMATCH", None, exp_val, act_val, None),
            )
        )

    # 2. Per-line rules
    for ln in lines:
        q = ln.quantity
        calc_line_total = q2(q * ln.unit_price)
        line_total_diff = abs(ln.line_total - calc_line_total)

        if is_number_duplicate:
            if line_total_diff > settings.amount_tolerance:
                impact = max(ZERO, q2(ln.line_total - calc_line_total))
                discrepancies.append(
                    EvaluatedDiscrepancy(
                        invoice_item_id=ln.invoice_item_id,
                        po_item_id=ln.po_item_id,
                        kind="LINE_TOTAL_MISMATCH",
                        severity="CRITICAL",
                        expected_value=calc_line_total,
                        actual_value=q2(ln.line_total),
                        amount_impact=impact,
                        message=f"Line {ln.line_no} ({ln.description}): line total {q2(ln.line_total)} != qty × unit_price ({calc_line_total}).",
                        related_invoice_id=None,
                        fingerprint=_fp("LINE_TOTAL_MISMATCH", ln.invoice_item_id, calc_line_total, q2(ln.line_total), None),
                    )
                )
            line_results.append(
                EvaluatedLineResult(
                    invoice_item_id=ln.invoice_item_id,
                    po_item_id=ln.po_item_id,
                    ordered_qty=ln.ordered_quantity,
                    received_qty_to_date=ln.received_qty,
                    prior_invoiced_qty=ln.prior_invoiced_qty,
                    invoiced_qty=q,
                    allowed_qty=None,
                    po_unit_price=ln.po_unit_price,
                    invoice_unit_price=ln.unit_price,
                    expected_line_total=None,
                    invoice_line_total=q2(ln.line_total),
                    variance_amount=None,
                    line_status="SKIPPED",
                )
            )
            continue

        if ln.po_item_id is None or ln.item_po_id != header.po_id or ln.ordered_quantity is None or ln.po_unit_price is None:
            discrepancies.append(
                EvaluatedDiscrepancy(
                    invoice_item_id=ln.invoice_item_id,
                    po_item_id=ln.po_item_id,
                    kind="UNMAPPED_LINE",
                    severity="CRITICAL",
                    expected_value=None,
                    actual_value=q2(ln.line_total),
                    amount_impact=q2(ln.line_total),
                    message=f"Line {ln.line_no} ({ln.description}) is not mapped to a valid item on PO {header.po_number}.",
                    related_invoice_id=None,
                    fingerprint=_fp("UNMAPPED_LINE", ln.invoice_item_id, None, q2(ln.line_total), None),
                )
            )
            line_results.append(
                EvaluatedLineResult(
                    invoice_item_id=ln.invoice_item_id,
                    po_item_id=ln.po_item_id,
                    ordered_qty=None,
                    received_qty_to_date=None,
                    prior_invoiced_qty=None,
                    invoiced_qty=q,
                    allowed_qty=None,
                    po_unit_price=None,
                    invoice_unit_price=ln.unit_price,
                    expected_line_total=None,
                    invoice_line_total=q2(ln.line_total),
                    variance_amount=q2(ln.line_total),
                    line_status="UNMAPPED",
                )
            )
            continue

        line_fired = False
        within_tol = False

        if line_total_diff > settings.amount_tolerance:
            line_fired = True
            impact = max(ZERO, q2(ln.line_total - calc_line_total))
            discrepancies.append(
                EvaluatedDiscrepancy(
                    invoice_item_id=ln.invoice_item_id,
                    po_item_id=ln.po_item_id,
                    kind="LINE_TOTAL_MISMATCH",
                    severity="CRITICAL",
                    expected_value=calc_line_total,
                    actual_value=q2(ln.line_total),
                    amount_impact=impact,
                    message=f"Line {ln.line_no} ({ln.description}): line total {q2(ln.line_total)} does not match qty × unit_price ({calc_line_total}).",
                    related_invoice_id=None,
                    fingerprint=_fp("LINE_TOTAL_MISMATCH", ln.invoice_item_id, calc_line_total, q2(ln.line_total), None),
                )
            )

        prior = ln.prior_invoiced_qty
        cum = prior + q
        received = ln.received_qty
        ordered = ln.ordered_quantity
        tol_q = settings.qty_tolerance_units

        received_excess = _clamp(cum - received, Decimal("0"), q)
        ordered_excess = _clamp(cum - ordered, Decimal("0"), q)
        not_received_excess = received_excess - ordered_excess

        allowed_qty = q if received_excess <= tol_q else (q - received_excess)

        if not_received_excess > tol_q:
            line_fired = True
            impact = q2(not_received_excess * ln.unit_price)
            discrepancies.append(
                EvaluatedDiscrepancy(
                    invoice_item_id=ln.invoice_item_id,
                    po_item_id=ln.po_item_id,
                    kind="QTY_NOT_RECEIVED",
                    severity="CRITICAL",
                    expected_value=allowed_qty,
                    actual_value=q,
                    amount_impact=impact,
                    message=(
                        f"{not_received_excess.normalize()} of {q.normalize()} units billed on line {ln.line_no} "
                        f"({ln.description}) were not received (ordered {ordered.normalize()}, received {received.normalize()})."
                    ),
                    related_invoice_id=None,
                    fingerprint=_fp("QTY_NOT_RECEIVED", ln.invoice_item_id, allowed_qty, q, None),
                )
            )
        elif received_excess > 0:
            within_tol = True

        if ordered_excess > tol_q:
            line_fired = True
            impact = q2(ordered_excess * ln.unit_price)
            remaining_ordered = max(Decimal("0"), ordered - prior)
            discrepancies.append(
                EvaluatedDiscrepancy(
                    invoice_item_id=ln.invoice_item_id,
                    po_item_id=ln.po_item_id,
                    kind="QTY_OVER_ORDERED",
                    severity="CRITICAL",
                    expected_value=remaining_ordered,
                    actual_value=q,
                    amount_impact=impact,
                    message=(
                        f"{ordered_excess.normalize()} of {q.normalize()} units billed on line {ln.line_no} "
                        f"({ln.description}) exceed ordered quantity {ordered.normalize()} (prior invoiced {prior.normalize()})."
                    ),
                    related_invoice_id=None,
                    fingerprint=_fp("QTY_OVER_ORDERED", ln.invoice_item_id, remaining_ordered, q, None),
                )
            )

        price_diff = ln.unit_price - ln.po_unit_price
        max_price_tol = max(
            settings.price_tolerance_abs,
            ln.po_unit_price * settings.price_tolerance_pct / Decimal("100"),
        )
        if abs(price_diff) > max_price_tol:
            line_fired = True
            if price_diff > 0:
                severity = "CRITICAL"
                impact = q2(allowed_qty * price_diff)
            else:
                severity = "WARNING"
                impact = ZERO
            discrepancies.append(
                EvaluatedDiscrepancy(
                    invoice_item_id=ln.invoice_item_id,
                    po_item_id=ln.po_item_id,
                    kind="PRICE_MISMATCH",
                    severity=severity,
                    expected_value=ln.po_unit_price,
                    actual_value=ln.unit_price,
                    amount_impact=impact,
                    message=(
                        f"Line {ln.line_no} ({ln.description}): unit price {ln.unit_price} differs from "
                        f"PO unit price {ln.po_unit_price} (diff {price_diff})."
                    ),
                    related_invoice_id=None,
                    fingerprint=_fp("PRICE_MISMATCH", ln.invoice_item_id, ln.po_unit_price, ln.unit_price, None),
                )
            )
        elif price_diff != 0:
            within_tol = True

        expected_line_total = q2(allowed_qty * ln.po_unit_price)
        variance_amount = q2(ln.line_total - expected_line_total)
        line_status = "DISCREPANCY" if line_fired else ("WITHIN_TOLERANCE" if within_tol else "OK")

        line_results.append(
            EvaluatedLineResult(
                invoice_item_id=ln.invoice_item_id,
                po_item_id=ln.po_item_id,
                ordered_qty=ordered,
                received_qty_to_date=received,
                prior_invoiced_qty=prior,
                invoiced_qty=q,
                allowed_qty=allowed_qty,
                po_unit_price=ln.po_unit_price,
                invoice_unit_price=ln.unit_price,
                expected_line_total=expected_line_total,
                invoice_line_total=q2(ln.line_total),
                variance_amount=variance_amount,
                line_status=line_status,
            )
        )

    critical_count = sum(1 for d in discrepancies if d.severity == "CRITICAL")
    warning_count = sum(1 for d in discrepancies if d.severity == "WARNING")
    total_disc_amount = q2(sum((d.amount_impact for d in discrepancies), ZERO))
    result_status = "FLAGGED" if (critical_count > 0 or warning_count > 0) else "MATCHED"

    return ReconciliationOutcome(
        result_status=result_status,
        critical_count=critical_count,
        warning_count=warning_count,
        total_discrepancy_amount=total_disc_amount,
        line_results=line_results,
        discrepancies=discrepancies,
    )
