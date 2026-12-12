from __future__ import annotations

import uuid
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import NotFoundError
from app.core.money import minor_units_to_decimal
from app.models.entities import PurchaseOrder, PurchaseOrderStatus, VendorQuote
from app.schemas.api import PurchaseOrderResponse
from app.services.procurement_service import serialize_line_item
from app.utils.pdf_generator import generate_purchase_order_pdf


def _po_load_options():
    return (
        selectinload(PurchaseOrder.purchase_request),
        selectinload(PurchaseOrder.department),
        selectinload(PurchaseOrder.issued_by),
        selectinload(PurchaseOrder.vendor_quote).selectinload(VendorQuote.line_items),
    )


def list_purchase_orders(db: Session, limit: int = 100, offset: int = 0) -> List[PurchaseOrder]:
    stmt = (
        select(PurchaseOrder)
        .options(*_po_load_options())
        .order_by(PurchaseOrder.issued_at.desc())
        .offset(offset)
        .limit(min(max(limit, 1), 200))
    )
    return list(db.scalars(stmt).unique().all())


def get_purchase_order(db: Session, po_id: uuid.UUID) -> PurchaseOrder:
    stmt = select(PurchaseOrder).options(*_po_load_options()).where(PurchaseOrder.id == po_id)
    po = db.scalar(stmt)
    if po is None:
        raise NotFoundError("Purchase order not found")
    return po


def serialize_purchase_order(po: PurchaseOrder) -> PurchaseOrderResponse:
    items = po.vendor_quote.line_items if po.vendor_quote else []
    return PurchaseOrderResponse(
        id=po.id,
        po_number=po.po_number,
        purchase_request_id=po.purchase_request_id,
        request_number=po.purchase_request.request_number,
        request_title=po.purchase_request.title,
        vendor_quote_id=po.vendor_quote_id,
        department_id=po.department_id,
        department_code=po.department.code,
        department_name=po.department.name,
        vendor_name=po.vendor_name,
        vendor_email=po.vendor_email,
        vendor_address=po.vendor_address,
        currency=po.currency,
        subtotal_minor=po.subtotal_minor,
        tax_minor=po.tax_minor,
        total_minor=po.total_minor,
        subtotal=str(minor_units_to_decimal(po.subtotal_minor)),
        tax=str(minor_units_to_decimal(po.tax_minor)),
        total=str(minor_units_to_decimal(po.total_minor)),
        status=PurchaseOrderStatus(po.status),
        issued_by_id=po.issued_by_id,
        issued_by_name=po.issued_by.full_name,
        issued_at=po.issued_at,
        line_items=[serialize_line_item(li) for li in items],
    )


def render_po_pdf_bytes(po: PurchaseOrder) -> bytes:
    quote = po.vendor_quote
    line_items = [
        {
            "description": li.description,
            "quantity": str(li.quantity.normalize()),
            "unit_price_minor": li.unit_price_minor,
            "line_total_minor": li.line_total_minor,
        }
        for li in (quote.line_items if quote else [])
    ]
    return generate_purchase_order_pdf(
        po_number=po.po_number,
        po_date=po.issued_at.strftime("%Y-%m-%d"),
        request_number=po.purchase_request.request_number,
        request_title=po.purchase_request.title,
        department_name=po.department.name,
        department_code=po.department.code,
        vendor_name=po.vendor_name,
        vendor_email=po.vendor_email,
        vendor_address=po.vendor_address,
        payment_terms=quote.payment_terms if quote else None,
        warranty_terms=quote.warranty_terms if quote else None,
        delivery_days=quote.delivery_days if quote else None,
        currency=po.currency,
        line_items=line_items,
        subtotal_minor=po.subtotal_minor,
        tax_minor=po.tax_minor,
        total_minor=po.total_minor,
        approved_by_name=po.issued_by.full_name,
        approved_at=po.issued_at.strftime("%Y-%m-%d %H:%M UTC"),
        status=po.status,
    )
