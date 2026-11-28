"""Vendor business service."""
from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import DuplicateResourceError, NotFoundError
from app.models.models import Vendor
from app.repositories.audit import append_audit_log
from app.repositories.vendors import get_vendor_by_id, get_vendor_stats, list_vendors
from app.schemas.vendors import VendorCreate, VendorUpdate


def list_vendors_service(
    db: Session,
    *,
    search: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[Vendor], int]:
    return list_vendors(db, search=search, status=status, page=page, page_size=page_size)


def create_vendor_service(db: Session, payload: VendorCreate, *, actor_user_id: int) -> Vendor:
    vendor = Vendor(
        name=payload.name.strip(),
        email=str(payload.email).lower() if payload.email else None,
        phone=payload.phone,
        address=payload.address,
        tax_id=payload.tax_id,
        status="ACTIVE",
    )
    try:
        db.add(vendor)
        db.flush()
        append_audit_log(
            db,
            entity_type="vendor",
            entity_id=vendor.id,
            action="VENDOR_CREATED",
            actor_user_id=actor_user_id,
            after={"name": vendor.name, "status": vendor.status, "tax_id": vendor.tax_id},
        )
        db.commit()
        db.refresh(vendor)
        return vendor
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateResourceError("Vendor with conflicting details already exists") from exc


def get_vendor_service(db: Session, vendor_id: int) -> Vendor:
    vendor = get_vendor_by_id(db, vendor_id)
    if vendor is None:
        raise NotFoundError(f"Vendor {vendor_id} not found")
    return vendor


def update_vendor_service(
    db: Session, vendor_id: int, payload: VendorUpdate, *, actor_user_id: int
) -> Vendor:
    vendor = get_vendor_by_id(db, vendor_id)
    if vendor is None:
        raise NotFoundError(f"Vendor {vendor_id} not found")

    before = {"name": vendor.name, "status": vendor.status, "email": vendor.email, "tax_id": vendor.tax_id}
    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        if field == "email" and val is not None:
            val = str(val).lower()
        if field == "name" and val is not None:
            val = val.strip()
        setattr(vendor, field, val)

    try:
        db.flush()
        append_audit_log(
            db,
            entity_type="vendor",
            entity_id=vendor.id,
            action="VENDOR_UPDATED",
            actor_user_id=actor_user_id,
            before=before,
            after={"name": vendor.name, "status": vendor.status, "email": vendor.email, "tax_id": vendor.tax_id},
        )
        db.commit()
        db.refresh(vendor)
        return vendor
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateResourceError("Vendor update violates unique or format constraints") from exc


def get_vendor_stats_service(db: Session, vendor_id: int) -> dict:
    get_vendor_service(db, vendor_id)
    return get_vendor_stats(db, vendor_id)
