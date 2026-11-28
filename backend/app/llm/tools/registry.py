"""Allowlisted read-only backend tools for the LedgerPilot AI Investigation Assistant."""
from __future__ import annotations

from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.llm.sanitize import cap_tool_response, sanitize_untrusted_text
from app.repositories.goods_receipts import list_grns_for_po
from app.repositories.invoices import list_invoices
from app.repositories.purchase_orders import list_pos
from app.repositories.reports import fetch_discrepancy_distribution, fetch_duplicate_report
from app.repositories.vendors import list_vendors
from app.services.exception_service import get_exception_summary_service, list_exceptions_service
from app.services.invoice_service import evaluate_approval_eligibility, get_invoice_detail_service
from app.services.po_service import get_po_detail_service
from app.services.vendor_service import get_vendor_service, get_vendor_stats_service


class _StrictBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchRecordsInput(_StrictBase):
    entity: Literal["invoice", "vendor", "purchase_order"] = Field(..., description="Entity type to search")
    query: str = Field(..., min_length=1, max_length=60, description="Search query string")
    limit: int = Field(default=5, ge=1, le=10, description="Max results (1..10)")


class InvoiceIdInput(_StrictBase):
    invoice_id: int = Field(..., ge=1, description="Numeric ID of the invoice")


class VendorHistoryInput(_StrictBase):
    vendor_id: int = Field(..., ge=1, description="Numeric ID of the vendor")
    limit: int = Field(default=10, ge=1, le=25, description="Max recent invoices (1..25)")


class OptionalVendorIdInput(_StrictBase):
    vendor_id: int | None = Field(default=None, ge=1, description="Optional vendor ID filter")


class POIdInput(_StrictBase):
    po_id: int = Field(..., ge=1, description="Numeric ID of the purchase order")


class DiscrepancySummaryInput(_StrictBase):
    vendor_id: int | None = Field(default=None, ge=1, description="Optional vendor ID filter")
    severity: Literal["CRITICAL", "WARNING"] | None = Field(default=None, description="CRITICAL or WARNING")
    kind: str | None = Field(default=None, description="Optional discrepancy kind")
    date_from: str | None = Field(default=None, description="Optional YYYY-MM-DD start date")
    date_to: str | None = Field(default=None, description="Optional YYYY-MM-DD end date")


class PendingApprovalsInput(_StrictBase):
    limit: int = Field(default=25, ge=1, le=50, description="Max invoices to return (1..50)")


def tool_search_records(db: Session, args: SearchRecordsInput) -> dict[str, Any]:
    if args.entity == "invoice":
        rows, total = list_invoices(db, search=args.query, page=1, page_size=args.limit)
        return {
            "entity": "invoice",
            "total_count": total,
            "matches": [
                {
                    "id": r["id"],
                    "invoice_number": r["invoice_number"],
                    "vendor": sanitize_untrusted_text(r["vendor_name"], 120),
                    "po_number": r["po_number"],
                    "status": r["status"],
                    "total_amount": str(r["total_amount"]),
                }
                for r in rows
            ],
        }
    if args.entity == "vendor":
        rows, total = list_vendors(db, search=args.query, page=1, page_size=args.limit)
        return {
            "entity": "vendor",
            "total_count": total,
            "matches": [
                {
                    "id": v.id,
                    "name": sanitize_untrusted_text(v.name, 120),
                    "status": v.status,
                    "tax_id": v.tax_id,
                }
                for v in rows
            ],
        }
    rows, total = list_pos(db, search=args.query, page=1, page_size=args.limit)
    return {
        "entity": "purchase_order",
        "total_count": total,
        "matches": [
            {
                "id": po.id,
                "po_number": po.po_number,
                "vendor": sanitize_untrusted_text(vname, 120),
                "status": po.status,
                "total_amount": str(po.total_amount),
            }
            for po, vname in rows
        ],
    }


def tool_get_invoice_details(db: Session, args: InvoiceIdInput) -> dict[str, Any]:
    try:
        detail = get_invoice_detail_service(db, args.invoice_id, user_role="analyst")
    except NotFoundError:
        return {"_error": ("NOT_FOUND", f"Invoice {args.invoice_id} does not exist.")}

    inv = detail["invoice"]
    return {
        "invoice": {
            "id": inv["id"],
            "invoice_number": inv["invoice_number"],
            "status": inv["status"],
            "invoice_date": str(inv["invoice_date"]),
            "due_date": str(inv["due_date"]) if inv["due_date"] else None,
            "subtotal": inv["subtotal"],
            "tax_amount": inv["tax_amount"],
            "total_amount": inv["total_amount"],
            "vendor_id": inv["vendor_id"],
            "vendor_name": sanitize_untrusted_text(inv["vendor_name"], 120),
            "po_id": inv["po_id"],
            "po_number": inv["po_number"],
            "open_critical_count": inv["open_critical_count"],
            "open_warning_count": inv["open_warning_count"],
        },
        "po_summary": detail["po_summary"],
        "grns": detail["grns"],
        "line_items": [
            {
                "description": sanitize_untrusted_text(lr.get("description"), 200),
                "ordered_qty": lr["ordered_qty"],
                "received_qty_to_date": lr["received_qty_to_date"],
                "prior_invoiced_qty": lr["prior_invoiced_qty"],
                "invoiced_qty": lr["invoiced_qty"],
                "allowed_qty": lr["allowed_qty"],
                "po_unit_price": lr["po_unit_price"],
                "invoice_unit_price": lr["invoice_unit_price"],
                "expected_line_total": lr["expected_line_total"],
                "invoice_line_total": lr["invoice_line_total"],
                "variance_amount": lr["variance_amount"],
                "line_status": lr["line_status"],
            }
            for lr in detail["line_comparison"]
        ],
        "approval": detail["approval"],
    }


def tool_get_invoice_discrepancies(db: Session, args: InvoiceIdInput) -> dict[str, Any]:
    try:
        detail = get_invoice_detail_service(db, args.invoice_id, user_role="analyst")
    except NotFoundError:
        return {"_error": ("NOT_FOUND", f"Invoice {args.invoice_id} does not exist.")}

    eligible, blocking_reasons = evaluate_approval_eligibility(db, args.invoice_id)
    total_disc = sum(float(d["amount_impact"]) for d in detail["discrepancies"])
    return {
        "invoice_id": args.invoice_id,
        "invoice_number": detail["invoice"]["invoice_number"],
        "invoice_status": detail["invoice"]["status"],
        "eligible_for_approval": eligible,
        "blocking_reasons": blocking_reasons,
        "total_discrepancy_amount": f"{total_disc:.2f}",
        "discrepancies": [
            {
                "id": d["id"],
                "kind": d["kind"],
                "severity": d["severity"],
                "expected_value": d["expected_value"],
                "actual_value": d["actual_value"],
                "amount_impact": d["amount_impact"],
                "message": d["message"],
                "resolution_status": d["resolution_status"],
                "related_invoice_id": d["related_invoice_id"],
            }
            for d in detail["discrepancies"]
        ],
    }


def tool_get_vendor_history(db: Session, args: VendorHistoryInput) -> dict[str, Any]:
    try:
        vendor = get_vendor_service(db, args.vendor_id)
    except NotFoundError:
        return {"_error": ("NOT_FOUND", f"Vendor {args.vendor_id} does not exist.")}

    stats = get_vendor_stats_service(db, args.vendor_id)
    invoices, total = list_invoices(db, vendor_id=args.vendor_id, page=1, page_size=args.limit)
    return {
        "vendor": {
            "id": vendor.id,
            "name": sanitize_untrusted_text(vendor.name, 120),
            "status": vendor.status,
            "tax_id": vendor.tax_id,
        },
        "stats": {
            "invoice_count": stats["invoice_count"],
            "total_billed": stats["total_billed"],
            "flagged_count": stats["flagged_count"],
            "flagged_rate": stats["flagged_rate"],
            "open_discrepancy_value": stats["open_discrepancy_value"],
            "last_invoice_date": str(stats["last_invoice_date"]) if stats["last_invoice_date"] else None,
        },
        "recent_invoices": [
            {
                "id": inv["id"],
                "invoice_number": inv["invoice_number"],
                "po_number": inv["po_number"],
                "invoice_date": str(inv["invoice_date"]),
                "total_amount": str(inv["total_amount"]),
                "status": inv["status"],
                "open_critical_count": inv["open_critical_count"],
            }
            for inv in invoices
        ],
        "total_invoices": total,
    }


def tool_get_purchase_order_status(db: Session, args: POIdInput) -> dict[str, Any]:
    try:
        po = get_po_detail_service(db, args.po_id)
    except NotFoundError:
        return {"_error": ("NOT_FOUND", f"Purchase Order {args.po_id} does not exist.")}

    return {
        "purchase_order": {
            "id": po["id"],
            "po_number": po["po_number"],
            "vendor_id": po["vendor_id"],
            "vendor_name": sanitize_untrusted_text(po["vendor_name"], 120),
            "order_date": str(po["order_date"]),
            "status": po["status"],
            "total_amount": po["total_amount"],
        },
        "items": [
            {
                "id": it["id"],
                "line_no": it["line_no"],
                "description": sanitize_untrusted_text(it["description"], 200),
                "ordered_quantity": it["ordered_quantity"],
                "unit_price": it["unit_price"],
                "line_total": it["line_total"],
                "received_qty": it["received_qty"],
                "invoiced_qty": it["invoiced_qty"],
                "outstanding_qty": it["outstanding_qty"],
            }
            for it in po["items"]
        ],
    }


def tool_get_goods_receipt_details(db: Session, args: POIdInput) -> dict[str, Any]:
    grns = list_grns_for_po(db, args.po_id)
    return {
        "po_id": args.po_id,
        "grn_count": len(grns),
        "goods_receipts": [
            {
                "id": g.id,
                "grn_number": g.grn_number,
                "receipt_date": str(g.receipt_date),
                "items": [
                    {
                        "po_item_id": gi.po_item_id,
                        "description": sanitize_untrusted_text(gi.po_item.description if gi.po_item else None, 200),
                        "received_quantity": str(gi.received_quantity),
                    }
                    for gi in g.items
                ],
            }
            for g in grns
        ],
    }


def tool_get_discrepancy_summary(db: Session, args: DiscrepancySummaryInput) -> dict[str, Any]:
    summary = get_exception_summary_service(db)
    dist = fetch_discrepancy_distribution(db, vendor_id=args.vendor_id)
    exceptions = list_exceptions_service(
        db, vendor_id=args.vendor_id, kind=args.kind, severity=args.severity
    )
    return {
        "summary": summary,
        "distribution": [
            {"kind": d["kind"], "severity": d["severity"], "count": int(d["count"]), "amount": str(d["amount"])}
            for d in dist
        ],
        "affected_invoices": [
            {
                "invoice_id": e["invoice_id"],
                "invoice_number": e["invoice_number"],
                "vendor_name": sanitize_untrusted_text(e["vendor_name"], 120),
                "po_number": e["po_number"],
                "total_amount": e["total_amount"],
                "discrepancy_count": len(e["discrepancies"]),
            }
            for e in exceptions[:10]
        ],
    }


def tool_find_duplicate_invoices(db: Session, args: OptionalVendorIdInput) -> dict[str, Any]:
    rows = fetch_duplicate_report(db, vendor_id=args.vendor_id)
    return {
        "count": len(rows),
        "duplicates": [
            {
                "invoice_id": r["invoice_id"],
                "invoice_number": r["invoice_number"],
                "duplicate_of_id": r["duplicate_of_invoice_id"],
                "duplicate_of_number": r["duplicate_of_number"],
                "vendor_name": sanitize_untrusted_text(r["vendor_name"], 120),
                "rule": r["rule"],
                "invoice_date": str(r["invoice_date"]),
                "total_amount": str(r["total_amount"]),
            }
            for r in rows
        ],
    }


def tool_get_pending_approvals(db: Session, args: PendingApprovalsInput) -> dict[str, Any]:
    matched, matched_total = list_invoices(db, status="MATCHED", page=1, page_size=args.limit)
    flagged, flagged_total = list_invoices(db, status="FLAGGED", page=1, page_size=args.limit)
    return {
        "matched_ready_for_approval": matched_total,
        "flagged_requiring_review": flagged_total,
        "matched_invoices": [
            {
                "id": i["id"],
                "invoice_number": i["invoice_number"],
                "vendor_name": sanitize_untrusted_text(i["vendor_name"], 120),
                "total_amount": str(i["total_amount"]),
            }
            for i in matched
        ],
        "flagged_invoices": [
            {
                "id": i["id"],
                "invoice_number": i["invoice_number"],
                "vendor_name": sanitize_untrusted_text(i["vendor_name"], 120),
                "total_amount": str(i["total_amount"]),
                "open_critical_count": i["open_critical_count"],
                "open_warning_count": i["open_warning_count"],
            }
            for i in flagged
        ],
    }


TOOL_REGISTRY: dict[str, tuple[type[BaseModel], Callable[[Session, Any], dict[str, Any]], str]] = {
    "search_records": (
        SearchRecordsInput,
        tool_search_records,
        "Search invoices, vendors, or purchase orders by number or name to resolve IDs.",
    ),
    "get_invoice_details": (
        InvoiceIdInput,
        tool_get_invoice_details,
        "Fetch full invoice header, PO summary, GRNs, line items, and approval status.",
    ),
    "get_invoice_discrepancies": (
        InvoiceIdInput,
        tool_get_invoice_discrepancies,
        "Fetch current-run discrepancies, approval eligibility, and blocking reasons for an invoice.",
    ),
    "get_vendor_history": (
        VendorHistoryInput,
        tool_get_vendor_history,
        "Fetch vendor summary stats and recent invoices.",
    ),
    "get_purchase_order_status": (
        POIdInput,
        tool_get_purchase_order_status,
        "Fetch PO header and per-item ordered, received, invoiced, and outstanding quantities.",
    ),
    "get_goods_receipt_details": (
        POIdInput,
        tool_get_goods_receipt_details,
        "Fetch all GRNs and received quantities for a PO.",
    ),
    "get_discrepancy_summary": (
        DiscrepancySummaryInput,
        tool_get_discrepancy_summary,
        "Fetch discrepancy counts/amounts by kind & severity plus top affected invoices.",
    ),
    "find_duplicate_invoices": (
        OptionalVendorIdInput,
        tool_find_duplicate_invoices,
        "Find duplicate or suspected duplicate invoices from v_invoice_duplicate_flags.",
    ),
    "get_pending_approvals": (
        PendingApprovalsInput,
        tool_get_pending_approvals,
        "List MATCHED and FLAGGED invoices awaiting an approval decision.",
    ),
}


def get_openai_tool_definitions() -> list[dict[str, Any]]:
    defs = []
    for name, (schema_cls, _, desc) in TOOL_REGISTRY.items():
        schema = schema_cls.model_json_schema()
        schema["additionalProperties"] = False
        if "properties" in schema:
            schema["required"] = list(schema["properties"].keys())
        defs.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": desc,
                    "strict": True,
                    "parameters": schema,
                },
            }
        )
    return defs


def execute_tool(db: Session, name: str, raw_arguments: dict[str, Any]) -> tuple[bool, dict[str, Any], str | None]:
    """Validate tool name & arguments, run handler, and wrap in canonical envelope."""
    entry = TOOL_REGISTRY.get(name)
    if entry is None:
        return False, {"ok": False, "error": {"code": "UNKNOWN_TOOL", "message": f"Unknown tool '{name}'"}}, "UNKNOWN_TOOL"

    schema_cls, fn, _ = entry
    try:
        parsed = schema_cls.model_validate(raw_arguments or {})
    except ValidationError as exc:
        return (
            False,
            {"ok": False, "error": {"code": "INVALID_ARGUMENTS", "message": str(exc)}},
            "INVALID_ARGUMENTS",
        )

    raw_data = fn(db, parsed)
    if "_error" in raw_data:
        err_code, err_msg = raw_data["_error"]
        return False, {"ok": False, "error": {"code": err_code, "message": err_msg}}, err_code

    capped, truncated = cap_tool_response(raw_data)
    return True, {"ok": True, "data": capped, "truncated": truncated}, None
