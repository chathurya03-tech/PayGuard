"""V1 API router – aggregates all v1 sub-routers."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.assistant import router as assistant_router
from app.api.v1.auth import router as auth_router
from app.api.v1.exceptions import router as exceptions_router
from app.api.v1.goods_receipts import router as grns_router
from app.api.v1.health import router as health_router
from app.api.v1.invoices import router as invoices_router
from app.api.v1.purchase_orders import router as pos_router
from app.api.v1.reports import router as reports_router
from app.api.v1.settings import router as settings_router
from app.api.v1.vendors import router as vendors_router

router = APIRouter()

router.include_router(health_router, prefix="", tags=["health"])
router.include_router(auth_router)
router.include_router(vendors_router)
router.include_router(pos_router)
router.include_router(grns_router)
router.include_router(invoices_router)
router.include_router(exceptions_router)
router.include_router(reports_router)
router.include_router(settings_router)
router.include_router(assistant_router)
