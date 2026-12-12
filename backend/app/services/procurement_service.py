from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import (
    ConflictError,
    InsufficientBudgetError,
    NotFoundError,
    ValidationError,
)
from app.core.money import (
    compute_line_total_minor,
    decimal_to_minor_units,
    minor_units_to_decimal,
    validate_currency,
)
from app.models.entities import (
    ActorType,
    AuditLog,
    Department,
    PurchaseOrder,
    PurchaseOrderStatus,
    PurchaseRequest,
    PurchaseRequestSource,
    PurchaseRequestStatus,
    QuoteLineItem,
    User,
    VendorQuote,
)
from app.schemas.api import (
    AuditLogResponse,
    BudgetCheckResponse,
    DashboardSummaryResponse,
    PurchaseOrderSummary,
    PurchaseRequestCreate,
    PurchaseRequestDetailResponse,
    PurchaseRequestSummaryResponse,
    PurchaseRequestUpdate,
    QuoteLineItemInput,
    QuoteLineItemResponse,
    VendorQuoteCreate,
    VendorQuoteResponse,
    VendorQuoteUpdate,
)
from app.services.audit_service import append_audit_log
from app.services.department_service import list_departments, serialize_department

EDITABLE_STATUSES = {
    PurchaseRequestStatus.DRAFT.value,
    PurchaseRequestStatus.PENDING_APPROVAL.value,
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _generate_pr_number(db: Session) -> str:
    year = _utcnow().year
    prefix = f"PR-{year}-"
    existing_count = db.scalar(
        select(func.count()).select_from(PurchaseRequest).where(PurchaseRequest.request_number.like(f"{prefix}%"))
    ) or 0
    seq = existing_count + 1
    while db.scalar(select(PurchaseRequest.id).where(PurchaseRequest.request_number == f"{prefix}{seq:04d}")) is not None:
        seq += 1
    return f"{prefix}{seq:04d}"


def _generate_po_number(db: Session) -> str:
    year = _utcnow().year
    prefix = f"PO-{year}-"
    existing_count = db.scalar(
        select(func.count()).select_from(PurchaseOrder).where(PurchaseOrder.po_number.like(f"{prefix}%"))
    ) or 0
    seq = existing_count + 1
    while db.scalar(select(PurchaseOrder.id).where(PurchaseOrder.po_number == f"{prefix}{seq:04d}")) is not None:
        seq += 1
    return f"{prefix}{seq:04d}"


def _compute_quote_financials(
    line_items_in: List[QuoteLineItemInput],
    subtotal_in: Optional[Decimal | str | int],
    tax_in: Decimal | str | int,
) -> tuple[list[dict], int, int, int]:
    """Always calculate line totals, subtotal, and grand total on the server."""
    tax_minor = decimal_to_minor_units(tax_in, "tax")
    computed_items: list[dict] = []

    if line_items_in:
        subtotal_minor = 0
        for item in line_items_in:
            unit_minor = decimal_to_minor_units(item.unit_price, "unit_price")
            qty = item.quantity if isinstance(item.quantity, Decimal) else Decimal(str(item.quantity).strip())
            line_total_minor = compute_line_total_minor(qty, unit_minor)
            computed_items.append(
                {
                    "description": item.description.strip(),
                    "quantity": qty,
                    "unit_price_minor": unit_minor,
                    "line_total_minor": line_total_minor,
                }
            )
            subtotal_minor += line_total_minor
    else:
        if subtotal_in is None:
            raise ValidationError("Provide either line_items or subtotal for a vendor quote")
        subtotal_minor = decimal_to_minor_units(subtotal_in, "subtotal")

    total_minor = subtotal_minor + tax_minor
    return computed_items, subtotal_minor, tax_minor, total_minor


def compute_budget_check(dept: Department, amount_minor: int) -> BudgetCheckResponse:
    avail_minor = dept.total_budget_minor - dept.spent_budget_minor
    sufficient = avail_minor >= amount_minor
    shortfall_minor = 0 if sufficient else (amount_minor - avail_minor)
    remaining_minor = avail_minor - amount_minor
    return BudgetCheckResponse(
        department_code=dept.code,
        currency=dept.currency,
        requested_amount_minor=amount_minor,
        available_budget_minor=avail_minor,
        requested_amount=str(minor_units_to_decimal(amount_minor)),
        available_budget=str(minor_units_to_decimal(avail_minor)),
        sufficient=sufficient,
        shortfall_minor=shortfall_minor,
        shortfall=str(minor_units_to_decimal(shortfall_minor)),
        remaining_after_purchase_minor=remaining_minor,
        remaining_after_purchase=str(minor_units_to_decimal(remaining_minor)),
    )


def _refresh_estimated_amount(pr: PurchaseRequest) -> None:
    """Keep PR estimated_amount_minor aligned with selected quote or lowest quote when present."""
    if not pr.quotes:
        return
    if pr.selected_quote_id:
        selected = next((q for q in pr.quotes if q.id == pr.selected_quote_id), None)
        if selected:
            pr.estimated_amount_minor = selected.total_minor
            return
    pr.estimated_amount_minor = min(q.total_minor for q in pr.quotes)


def serialize_line_item(item: QuoteLineItem) -> QuoteLineItemResponse:
    return QuoteLineItemResponse(
        id=item.id,
        description=item.description,
        quantity=str(item.quantity.normalize()),
        unit_price_minor=item.unit_price_minor,
        line_total_minor=item.line_total_minor,
        unit_price=str(minor_units_to_decimal(item.unit_price_minor)),
        line_total=str(minor_units_to_decimal(item.line_total_minor)),
    )


def serialize_quote(quote: VendorQuote) -> VendorQuoteResponse:
    return VendorQuoteResponse(
        id=quote.id,
        purchase_request_id=quote.purchase_request_id,
        vendor_name=quote.vendor_name,
        vendor_email=quote.vendor_email,
        vendor_address=quote.vendor_address,
        quote_reference=quote.quote_reference,
        currency=quote.currency,
        subtotal_minor=quote.subtotal_minor,
        tax_minor=quote.tax_minor,
        total_minor=quote.total_minor,
        subtotal=str(minor_units_to_decimal(quote.subtotal_minor)),
        tax=str(minor_units_to_decimal(quote.tax_minor)),
        total=str(minor_units_to_decimal(quote.total_minor)),
        delivery_days=quote.delivery_days,
        payment_terms=quote.payment_terms,
        warranty_terms=quote.warranty_terms,
        notes=quote.notes,
        is_recommended_externally=quote.is_recommended_externally,
        line_items=[serialize_line_item(li) for li in quote.line_items],
        created_at=quote.created_at,
        updated_at=quote.updated_at,
    )


def serialize_pr_summary(pr: PurchaseRequest) -> PurchaseRequestSummaryResponse:
    lowest = min((q.total_minor for q in pr.quotes), default=None)
    return PurchaseRequestSummaryResponse(
        id=pr.id,
        request_number=pr.request_number,
        title=pr.title,
        category=pr.category,
        department_id=pr.department_id,
        department_code=pr.department.code,
        department_name=pr.department.name,
        requester_id=pr.requester_id,
        requester_name=pr.requester.full_name if pr.requester else None,
        source=PurchaseRequestSource(pr.source),
        status=PurchaseRequestStatus(pr.status),
        currency=pr.currency,
        estimated_amount_minor=pr.estimated_amount_minor,
        estimated_amount=str(minor_units_to_decimal(pr.estimated_amount_minor)),
        approved_amount_minor=pr.approved_amount_minor,
        approved_amount=(
            str(minor_units_to_decimal(pr.approved_amount_minor))
            if pr.approved_amount_minor is not None
            else None
        ),
        selected_quote_id=pr.selected_quote_id,
        quote_count=len(pr.quotes),
        lowest_quote_minor=lowest,
        lowest_quote=str(minor_units_to_decimal(lowest)) if lowest is not None else None,
        po_number=pr.purchase_order.po_number if pr.purchase_order else None,
        created_at=pr.created_at,
        updated_at=pr.updated_at,
    )


def serialize_pr_detail(pr: PurchaseRequest) -> PurchaseRequestDetailResponse:
    target_amount = pr.approved_amount_minor if pr.approved_amount_minor is not None else pr.estimated_amount_minor
    if pr.selected_quote_id and pr.status in EDITABLE_STATUSES:
        sel = next((q for q in pr.quotes if q.id == pr.selected_quote_id), None)
        if sel:
            target_amount = sel.total_minor

    po_summary = None
    if pr.purchase_order:
        po = pr.purchase_order
        po_summary = PurchaseOrderSummary(
            id=po.id,
            po_number=po.po_number,
            vendor_name=po.vendor_name,
            currency=po.currency,
            subtotal_minor=po.subtotal_minor,
            tax_minor=po.tax_minor,
            total_minor=po.total_minor,
            subtotal=str(minor_units_to_decimal(po.subtotal_minor)),
            tax=str(minor_units_to_decimal(po.tax_minor)),
            total=str(minor_units_to_decimal(po.total_minor)),
            status=PurchaseOrderStatus(po.status),
            issued_at=po.issued_at,
        )

    return PurchaseRequestDetailResponse(
        id=pr.id,
        request_number=pr.request_number,
        title=pr.title,
        description=pr.description,
        category=pr.category,
        department_id=pr.department_id,
        department_code=pr.department.code,
        department_name=pr.department.name,
        requester_id=pr.requester_id,
        requester_name=pr.requester.full_name if pr.requester else None,
        source=PurchaseRequestSource(pr.source),
        status=PurchaseRequestStatus(pr.status),
        currency=pr.currency,
        estimated_amount_minor=pr.estimated_amount_minor,
        estimated_amount=str(minor_units_to_decimal(pr.estimated_amount_minor)),
        selected_quote_id=pr.selected_quote_id,
        approved_amount_minor=pr.approved_amount_minor,
        approved_amount=(
            str(minor_units_to_decimal(pr.approved_amount_minor))
            if pr.approved_amount_minor is not None
            else None
        ),
        approved_by_name=pr.approved_by.full_name if pr.approved_by else None,
        approved_at=pr.approved_at,
        rejected_by_name=pr.rejected_by.full_name if pr.rejected_by else None,
        rejected_at=pr.rejected_at,
        rejection_reason=pr.rejection_reason,
        recommendation_notes=pr.recommendation_notes,
        quotes=[serialize_quote(q) for q in pr.quotes],
        budget_check=compute_budget_check(pr.department, target_amount),
        purchase_order=po_summary,
        created_at=pr.created_at,
        updated_at=pr.updated_at,
    )


def _pr_load_options():
    return (
        selectinload(PurchaseRequest.department),
        selectinload(PurchaseRequest.requester),
        selectinload(PurchaseRequest.approved_by),
        selectinload(PurchaseRequest.rejected_by),
        selectinload(PurchaseRequest.quotes).selectinload(VendorQuote.line_items),
        selectinload(PurchaseRequest.purchase_order),
    )


def get_purchase_request(db: Session, pr_id: uuid.UUID) -> PurchaseRequest:
    stmt = select(PurchaseRequest).options(*_pr_load_options()).where(PurchaseRequest.id == pr_id)
    pr = db.scalar(stmt)
    if pr is None:
        raise NotFoundError("Purchase request not found")
    return pr


def get_purchase_request_by_number(db: Session, request_number: str) -> PurchaseRequest:
    stmt = (
        select(PurchaseRequest)
        .options(*_pr_load_options())
        .where(PurchaseRequest.request_number == request_number.strip().upper())
    )
    pr = db.scalar(stmt)
    if pr is None:
        raise NotFoundError(f"Purchase request '{request_number}' not found")
    return pr


def list_purchase_requests(
    db: Session,
    *,
    status: Optional[str] = None,
    department_id: Optional[uuid.UUID] = None,
    source: Optional[str] = None,
    q: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[PurchaseRequest]:
    stmt = select(PurchaseRequest).options(*_pr_load_options())
    if status:
        stmt = stmt.where(PurchaseRequest.status == status.strip().upper())
    if department_id:
        stmt = stmt.where(PurchaseRequest.department_id == department_id)
    if source:
        stmt = stmt.where(PurchaseRequest.source == source.strip().upper())
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                PurchaseRequest.title.ilike(pattern),
                PurchaseRequest.request_number.ilike(pattern),
                PurchaseRequest.category.ilike(pattern),
            )
        )
    stmt = stmt.order_by(PurchaseRequest.created_at.desc()).offset(offset).limit(min(max(limit, 1), 200))
    return list(db.scalars(stmt).unique().all())


def _create_quote_model(
    db: Session,
    pr: PurchaseRequest,
    payload: VendorQuoteCreate,
) -> VendorQuote:
    currency = validate_currency(payload.currency) if payload.currency else pr.currency
    if currency != pr.currency:
        raise ValidationError(
            f"Quote currency '{currency}' must match purchase request currency '{pr.currency}'"
        )

    items_data, subtotal_minor, tax_minor, total_minor = _compute_quote_financials(
        payload.line_items,
        payload.subtotal,
        payload.tax,
    )
    quote = VendorQuote(
        purchase_request_id=pr.id,
        vendor_name=payload.vendor_name.strip(),
        vendor_email=str(payload.vendor_email).strip().lower() if payload.vendor_email else None,
        vendor_address=payload.vendor_address.strip() if payload.vendor_address else None,
        quote_reference=payload.quote_reference.strip() if payload.quote_reference else None,
        currency=currency,
        subtotal_minor=subtotal_minor,
        tax_minor=tax_minor,
        total_minor=total_minor,
        delivery_days=payload.delivery_days,
        payment_terms=payload.payment_terms.strip() if payload.payment_terms else None,
        warranty_terms=payload.warranty_terms.strip() if payload.warranty_terms else None,
        notes=payload.notes.strip() if payload.notes else None,
        is_recommended_externally=payload.is_recommended_externally,
    )
    db.add(quote)
    db.flush()
    for item in items_data:
        db.add(QuoteLineItem(vendor_quote_id=quote.id, **item))
    db.flush()
    return quote


def create_purchase_request(
    db: Session,
    payload: PurchaseRequestCreate,
    *,
    actor_type: ActorType = ActorType.USER,
    actor_id: Optional[uuid.UUID] = None,
    actor_label: str = "System",
    source: PurchaseRequestSource = PurchaseRequestSource.WEB_UI,
    idempotency_key: Optional[str] = None,
) -> PurchaseRequest:
    cleaned_key = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    if cleaned_key:
        existing_pr_id = db.scalar(
            select(PurchaseRequest.id).where(PurchaseRequest.idempotency_key == cleaned_key)
        )
        if existing_pr_id is not None:
            existing_pr = get_purchase_request(db, existing_pr_id)
            incoming_currency = validate_currency(payload.currency)
            incoming_quotes_sig = sorted(
                (
                    q.vendor_name.strip().lower(),
                    _compute_quote_financials(q.line_items, q.subtotal, q.tax)[3],
                )
                for q in payload.quotes
            )
            existing_quotes_sig = sorted(
                (q.vendor_name.strip().lower(), q.total_minor)
                for q in existing_pr.quotes
            )
            matches = (
                existing_pr.title == payload.title.strip()
                and existing_pr.department_id == payload.department_id
                and existing_pr.category == payload.category.strip()
                and existing_pr.currency == incoming_currency
                and existing_quotes_sig == incoming_quotes_sig
            )
            if not matches:
                raise ConflictError(
                    "Idempotency key has already been used with a different purchase request payload.",
                    details={"existing_request_number": existing_pr.request_number},
                )
            return existing_pr

    dept = db.get(Department, payload.department_id)
    if dept is None:
        raise NotFoundError("Department not found")

    currency = validate_currency(payload.currency)
    if currency != dept.currency:
        raise ValidationError(
            f"Purchase request currency '{currency}' must match department currency '{dept.currency}'"
        )

    est_minor = (
        decimal_to_minor_units(payload.estimated_amount, "estimated_amount")
        if payload.estimated_amount is not None
        else 0
    )

    pr = PurchaseRequest(
        request_number=_generate_pr_number(db),
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        category=payload.category.strip(),
        department_id=dept.id,
        requester_id=actor_id if actor_type == ActorType.USER else None,
        source=source.value,
        # Guardrail: Always created as DRAFT regardless of caller (especially MCP).
        status=PurchaseRequestStatus.DRAFT.value,
        currency=currency,
        estimated_amount_minor=est_minor,
        recommendation_notes=payload.recommendation_notes.strip() if payload.recommendation_notes else None,
        idempotency_key=cleaned_key,
    )
    db.add(pr)
    db.flush()

    created_quotes = [_create_quote_model(db, pr, q) for q in payload.quotes]
    if created_quotes:
        pr.estimated_amount_minor = min(q.total_minor for q in created_quotes)

    action = "PR_CREATED_VIA_MCP" if source == PurchaseRequestSource.MCP_CLAUDE else "PR_CREATED"
    append_audit_log(
        db,
        entity_type="purchase_request",
        entity_id=pr.id,
        action=action,
        actor_type=actor_type,
        actor_id=actor_id,
        actor_label=actor_label,
        details={
            "request_number": pr.request_number,
            "department_code": dept.code,
            "source": pr.source,
            "currency": pr.currency,
            "estimated_amount_minor": pr.estimated_amount_minor,
            "quotes_count": len(created_quotes),
        },
    )
    db.commit()
    return get_purchase_request(db, pr.id)


def update_purchase_request(
    db: Session,
    pr_id: uuid.UUID,
    payload: PurchaseRequestUpdate,
    actor: User,
) -> PurchaseRequest:
    pr = db.scalar(select(PurchaseRequest).where(PurchaseRequest.id == pr_id).with_for_update())
    if pr is None:
        raise NotFoundError("Purchase request not found")

    if pr.status not in EDITABLE_STATUSES:
        raise ConflictError(
            f"Cannot edit a purchase request in '{pr.status}' status. Financial records are locked."
        )

    changes: dict = {}
    if payload.title is not None:
        changes["title"] = {"from": pr.title, "to": payload.title.strip()}
        pr.title = payload.title.strip()
    if payload.description is not None:
        pr.description = payload.description.strip()
        changes["description"] = "updated"
    if payload.category is not None:
        changes["category"] = {"from": pr.category, "to": payload.category.strip()}
        pr.category = payload.category.strip()
    if payload.recommendation_notes is not None:
        pr.recommendation_notes = payload.recommendation_notes.strip()
        changes["recommendation_notes"] = "updated"
    if payload.department_id is not None and payload.department_id != pr.department_id:
        dept = db.get(Department, payload.department_id)
        if dept is None:
            raise NotFoundError("Target department not found")
        if dept.currency != pr.currency:
            raise ValidationError(
                f"Target department currency '{dept.currency}' does not match PR currency '{pr.currency}'"
            )
        changes["department_id"] = {"from": str(pr.department_id), "to": str(dept.id)}
        pr.department_id = dept.id

    if payload.selected_quote_id is not None:
        quote = db.get(VendorQuote, payload.selected_quote_id)
        if quote is None or quote.purchase_request_id != pr.id:
            raise ValidationError("Selected quotation does not belong to this purchase request")
        changes["selected_quote_id"] = {
            "from": str(pr.selected_quote_id) if pr.selected_quote_id else None,
            "to": str(quote.id),
            "vendor_name": quote.vendor_name,
            "total_minor": quote.total_minor,
        }
        pr.selected_quote_id = quote.id
        pr.estimated_amount_minor = quote.total_minor
    elif payload.estimated_amount is not None:
        est_minor = decimal_to_minor_units(payload.estimated_amount, "estimated_amount")
        changes["estimated_amount_minor"] = {"from": pr.estimated_amount_minor, "to": est_minor}
        pr.estimated_amount_minor = est_minor

    if changes:
        action = "QUOTE_SELECTED" if list(changes.keys()) == ["selected_quote_id"] else "PR_UPDATED"
        append_audit_log(
            db,
            entity_type="purchase_request",
            entity_id=pr.id,
            action=action,
            actor_type=ActorType.USER,
            actor_id=actor.id,
            actor_label=f"{actor.full_name} ({actor.role})",
            details=changes,
        )
        db.commit()
    return get_purchase_request(db, pr.id)


def add_vendor_quote(
    db: Session,
    pr_id: uuid.UUID,
    payload: VendorQuoteCreate,
    *,
    actor_type: ActorType = ActorType.USER,
    actor_id: Optional[uuid.UUID] = None,
    actor_label: str = "System",
) -> VendorQuote:
    pr = db.scalar(select(PurchaseRequest).where(PurchaseRequest.id == pr_id).with_for_update())
    if pr is None:
        raise NotFoundError("Purchase request not found")

    if pr.status not in EDITABLE_STATUSES:
        raise ConflictError(
            f"Cannot add quotes to a purchase request in '{pr.status}' status."
        )

    quote = _create_quote_model(db, pr, payload)
    db.refresh(pr, ["quotes"])
    _refresh_estimated_amount(pr)

    append_audit_log(
        db,
        entity_type="purchase_request",
        entity_id=pr.id,
        action="QUOTE_ADDED",
        actor_type=actor_type,
        actor_id=actor_id,
        actor_label=actor_label,
        details={
            "quote_id": str(quote.id),
            "vendor_name": quote.vendor_name,
            "subtotal_minor": quote.subtotal_minor,
            "tax_minor": quote.tax_minor,
            "total_minor": quote.total_minor,
        },
    )
    db.commit()
    return db.scalar(
        select(VendorQuote)
        .options(selectinload(VendorQuote.line_items))
        .where(VendorQuote.id == quote.id)
    )


def update_vendor_quote(
    db: Session,
    quote_id: uuid.UUID,
    payload: VendorQuoteUpdate,
    actor: User,
) -> VendorQuote:
    quote = db.scalar(
        select(VendorQuote)
        .options(selectinload(VendorQuote.line_items))
        .where(VendorQuote.id == quote_id)
        .with_for_update()
    )
    if quote is None:
        raise NotFoundError("Vendor quote not found")

    pr = db.scalar(
        select(PurchaseRequest).where(PurchaseRequest.id == quote.purchase_request_id).with_for_update()
    )
    if pr is None or pr.status not in EDITABLE_STATUSES:
        raise ConflictError(
            f"Cannot edit quotation while purchase request is in '{pr.status if pr else 'UNKNOWN'}' status."
        )

    if payload.vendor_name is not None:
        quote.vendor_name = payload.vendor_name.strip()
    if payload.vendor_email is not None:
        quote.vendor_email = str(payload.vendor_email).strip().lower()
    if payload.vendor_address is not None:
        quote.vendor_address = payload.vendor_address.strip()
    if payload.quote_reference is not None:
        quote.quote_reference = payload.quote_reference.strip()
    if payload.delivery_days is not None:
        quote.delivery_days = payload.delivery_days
    if payload.payment_terms is not None:
        quote.payment_terms = payload.payment_terms.strip()
    if payload.warranty_terms is not None:
        quote.warranty_terms = payload.warranty_terms.strip()
    if payload.notes is not None:
        quote.notes = payload.notes.strip()
    if payload.is_recommended_externally is not None:
        quote.is_recommended_externally = payload.is_recommended_externally

    if payload.line_items is not None or payload.subtotal is not None or payload.tax is not None:
        tax_input = (
            payload.tax
            if payload.tax is not None
            else minor_units_to_decimal(quote.tax_minor)
        )
        if payload.line_items is not None:
            items_data, subtotal_minor, tax_minor, total_minor = _compute_quote_financials(
                payload.line_items, None, tax_input
            )
            for existing in list(quote.line_items):
                db.delete(existing)
            db.flush()
            for item in items_data:
                db.add(QuoteLineItem(vendor_quote_id=quote.id, **item))
        else:
            subtotal_input = (
                payload.subtotal
                if payload.subtotal is not None
                else minor_units_to_decimal(quote.subtotal_minor)
            )
            subtotal_minor = decimal_to_minor_units(subtotal_input, "subtotal")
            tax_minor = decimal_to_minor_units(tax_input, "tax")
            total_minor = subtotal_minor + tax_minor

        quote.subtotal_minor = subtotal_minor
        quote.tax_minor = tax_minor
        quote.total_minor = total_minor

    db.flush()
    db.refresh(pr, ["quotes"])
    _refresh_estimated_amount(pr)

    append_audit_log(
        db,
        entity_type="purchase_request",
        entity_id=pr.id,
        action="QUOTE_UPDATED",
        actor_type=ActorType.USER,
        actor_id=actor.id,
        actor_label=f"{actor.full_name} ({actor.role})",
        details={
            "quote_id": str(quote.id),
            "vendor_name": quote.vendor_name,
            "total_minor": quote.total_minor,
        },
    )
    db.commit()
    return db.scalar(
        select(VendorQuote)
        .options(selectinload(VendorQuote.line_items))
        .where(VendorQuote.id == quote.id)
    )


def submit_purchase_request(db: Session, pr_id: uuid.UUID, actor: User) -> PurchaseRequest:
    pr = db.scalar(select(PurchaseRequest).where(PurchaseRequest.id == pr_id).with_for_update())
    if pr is None:
        raise NotFoundError("Purchase request not found")

    if pr.status != PurchaseRequestStatus.DRAFT.value:
        raise ConflictError(
            f"Only DRAFT purchase requests can be submitted for approval (current status: '{pr.status}')."
        )

    quotes_count = db.scalar(
        select(func.count()).select_from(VendorQuote).where(VendorQuote.purchase_request_id == pr.id)
    ) or 0
    if quotes_count == 0:
        raise ValidationError("Add at least one vendor quotation before submitting for approval.")

    if pr.selected_quote_id is None:
        raise ValidationError("Select a preferred vendor quotation before submitting for approval.")

    selected = db.get(VendorQuote, pr.selected_quote_id)
    if selected is None or selected.purchase_request_id != pr.id:
        raise ValidationError("Selected quotation does not belong to this purchase request.")

    pr.status = PurchaseRequestStatus.PENDING_APPROVAL.value
    pr.estimated_amount_minor = selected.total_minor

    append_audit_log(
        db,
        entity_type="purchase_request",
        entity_id=pr.id,
        action="PR_SUBMITTED",
        actor_type=ActorType.USER,
        actor_id=actor.id,
        actor_label=f"{actor.full_name} ({actor.role})",
        details={
            "request_number": pr.request_number,
            "selected_quote_id": str(selected.id),
            "vendor_name": selected.vendor_name,
            "total_minor": selected.total_minor,
        },
    )
    db.commit()
    return get_purchase_request(db, pr.id)


def approve_purchase_request(
    db: Session,
    pr_id: uuid.UUID,
    actor: User,
    selected_quote_id: Optional[uuid.UUID] = None,
) -> PurchaseRequest:
    """Transaction-safe approval with row-level locking on PR and Department."""
    try:
        # 1. Lock PurchaseRequest row to serialize concurrent approvals
        pr = db.scalar(
            select(PurchaseRequest)
            .where(PurchaseRequest.id == pr_id)
            .with_for_update()
        )
        if pr is None:
            raise NotFoundError("Purchase request not found")

        # 2. Enforce strict lifecycle and prevent duplicate approval
        if pr.status == PurchaseRequestStatus.APPROVED.value:
            raise ConflictError("Purchase request has already been approved.")
        if pr.status != PurchaseRequestStatus.PENDING_APPROVAL.value:
            raise ConflictError(
                f"Only PENDING_APPROVAL requests can be approved (current status: '{pr.status}')."
            )

        # 3. Resolve and verify selected quote belongs to this PR
        quote_id = selected_quote_id or pr.selected_quote_id
        if quote_id is None:
            raise ValidationError("A preferred vendor quotation must be selected before approval.")

        quote = db.get(VendorQuote, quote_id)
        if quote is None or quote.purchase_request_id != pr.id:
            raise ValidationError("Selected quotation does not belong to this purchase request.")

        # 4. Double-check no existing PO for this PR (DB UNIQUE constraint also protects)
        existing_po = db.scalar(
            select(PurchaseOrder.id).where(PurchaseOrder.purchase_request_id == pr.id)
        )
        if existing_po is not None:
            raise ConflictError("A purchase order already exists for this purchase request.")

        # 5. Lock Department row to serialize concurrent budget deductions
        dept = db.scalar(
            select(Department)
            .where(Department.id == pr.department_id)
            .with_for_update()
        )
        if dept is None:
            raise NotFoundError("Department not found")

        if dept.currency != quote.currency:
            raise ValidationError(
                f"Currency mismatch between department ({dept.currency}) and quote ({quote.currency})."
            )

        available_minor = dept.total_budget_minor - dept.spent_budget_minor
        if available_minor < quote.total_minor:
            shortfall_minor = quote.total_minor - available_minor
            raise InsufficientBudgetError(
                f"Insufficient budget in {dept.name} ({dept.code}). "
                f"Available: {minor_units_to_decimal(available_minor)} {dept.currency}, "
                f"Required: {minor_units_to_decimal(quote.total_minor)} {quote.currency}, "
                f"Shortfall: {minor_units_to_decimal(shortfall_minor)} {dept.currency}.",
                details={
                    "department_code": dept.code,
                    "available_budget_minor": available_minor,
                    "required_amount_minor": quote.total_minor,
                    "shortfall_minor": shortfall_minor,
                    "currency": dept.currency,
                },
            )

        # 6. Atomically deduct budget, approve PR, issue PO, and record audit logs
        now = _utcnow()
        dept.spent_budget_minor += quote.total_minor

        pr.selected_quote_id = quote.id
        pr.estimated_amount_minor = quote.total_minor
        pr.approved_amount_minor = quote.total_minor
        pr.status = PurchaseRequestStatus.APPROVED.value
        pr.approved_by_id = actor.id
        pr.approved_at = now

        po = PurchaseOrder(
            po_number=_generate_po_number(db),
            purchase_request_id=pr.id,
            vendor_quote_id=quote.id,
            department_id=dept.id,
            vendor_name=quote.vendor_name,
            vendor_email=quote.vendor_email,
            vendor_address=quote.vendor_address,
            currency=quote.currency,
            subtotal_minor=quote.subtotal_minor,
            tax_minor=quote.tax_minor,
            total_minor=quote.total_minor,
            status=PurchaseOrderStatus.ISSUED.value,
            issued_by_id=actor.id,
            issued_at=now,
        )
        db.add(po)
        db.flush()

        actor_label = f"{actor.full_name} ({actor.role})"
        append_audit_log(
            db,
            entity_type="purchase_request",
            entity_id=pr.id,
            action="PR_APPROVED",
            actor_type=ActorType.USER,
            actor_id=actor.id,
            actor_label=actor_label,
            details={
                "request_number": pr.request_number,
                "vendor_name": quote.vendor_name,
                "approved_amount_minor": quote.total_minor,
                "currency": quote.currency,
                "department_code": dept.code,
                "department_spent_after_minor": dept.spent_budget_minor,
                "po_number": po.po_number,
            },
        )
        append_audit_log(
            db,
            entity_type="purchase_order",
            entity_id=po.id,
            action="PO_GENERATED",
            actor_type=ActorType.USER,
            actor_id=actor.id,
            actor_label=actor_label,
            details={
                "po_number": po.po_number,
                "request_number": pr.request_number,
                "vendor_name": po.vendor_name,
                "total_minor": po.total_minor,
                "currency": po.currency,
            },
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Approval conflicted with another concurrent transaction.") from exc
    except Exception:
        db.rollback()
        raise

    return get_purchase_request(db, pr_id)


def reject_purchase_request(
    db: Session,
    pr_id: uuid.UUID,
    reason: str,
    actor: User,
) -> PurchaseRequest:
    cleaned_reason = reason.strip()
    if len(cleaned_reason) < 3:
        raise ValidationError("A rejection reason of at least 3 characters is required.")

    pr = db.scalar(select(PurchaseRequest).where(PurchaseRequest.id == pr_id).with_for_update())
    if pr is None:
        raise NotFoundError("Purchase request not found")

    if pr.status == PurchaseRequestStatus.REJECTED.value:
        raise ConflictError("Purchase request has already been rejected.")
    if pr.status != PurchaseRequestStatus.PENDING_APPROVAL.value:
        raise ConflictError(
            f"Only PENDING_APPROVAL requests can be rejected (current status: '{pr.status}')."
        )

    now = _utcnow()
    pr.status = PurchaseRequestStatus.REJECTED.value
    pr.rejected_by_id = actor.id
    pr.rejected_at = now
    pr.rejection_reason = cleaned_reason

    append_audit_log(
        db,
        entity_type="purchase_request",
        entity_id=pr.id,
        action="PR_REJECTED",
        actor_type=ActorType.USER,
        actor_id=actor.id,
        actor_label=f"{actor.full_name} ({actor.role})",
        details={
            "request_number": pr.request_number,
            "rejection_reason": cleaned_reason,
        },
    )
    db.commit()
    return get_purchase_request(db, pr.id)


def get_dashboard_summary(db: Session) -> DashboardSummaryResponse:
    departments = list_departments(db)
    total_budget = sum(d.total_budget_minor for d in departments)
    total_spent = sum(d.spent_budget_minor for d in departments)
    total_avail = total_budget - total_spent
    util = round((total_spent / total_budget) * 100, 2) if total_budget > 0 else 0.0

    status_counts = dict(
        db.execute(
            select(PurchaseRequest.status, func.count()).group_by(PurchaseRequest.status)
        ).all()
    )
    total_requests = sum(status_counts.values())
    mcp_count = db.scalar(
        select(func.count())
        .select_from(PurchaseRequest)
        .where(PurchaseRequest.source == PurchaseRequestSource.MCP_CLAUDE.value)
    ) or 0
    po_count = db.scalar(select(func.count()).select_from(PurchaseOrder)) or 0

    recent_logs = list(
        db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(10)).all()
    )
    currency = departments[0].currency if departments else "INR"

    return DashboardSummaryResponse(
        currency=currency,
        total_budget_minor=total_budget,
        total_spent_minor=total_spent,
        total_available_minor=total_avail,
        total_budget=str(minor_units_to_decimal(total_budget)),
        total_spent=str(minor_units_to_decimal(total_spent)),
        total_available=str(minor_units_to_decimal(total_avail)),
        overall_utilization_percent=util,
        total_requests=total_requests,
        pending_approvals=status_counts.get(PurchaseRequestStatus.PENDING_APPROVAL.value, 0),
        approved_requests=status_counts.get(PurchaseRequestStatus.APPROVED.value, 0),
        rejected_requests=status_counts.get(PurchaseRequestStatus.REJECTED.value, 0),
        draft_requests=status_counts.get(PurchaseRequestStatus.DRAFT.value, 0),
        total_purchase_orders=po_count,
        mcp_created_requests=mcp_count,
        departments=[serialize_department(d) for d in departments],
        recent_audit_logs=[
            AuditLogResponse(
                id=log.id,
                entity_type=log.entity_type,
                entity_id=log.entity_id,
                action=log.action,
                actor_type=log.actor_type,
                actor_id=log.actor_id,
                actor_label=log.actor_label,
                details_json=log.details_json,
                created_at=log.created_at,
            )
            for log in recent_logs
        ],
    )
