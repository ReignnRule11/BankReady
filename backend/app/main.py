import hashlib
import json
import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import AuditEvent, Business, BusinessMembership, CreditRepayment, FinancialRecord
from app.security.authentication import AuthenticatedUser, get_current_user
from app.security.authorization import require_business_access

MAX_AMOUNT_MINOR = 9_223_372_036_854_775_807
WRITER_ROLES = {"owner", "admin", "bookkeeper"}


class BusinessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    currency: str = Field(default="NGN", pattern="^[A-Z]{3}$")

    @field_validator("name")
    @classmethod
    def normalise_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Business name cannot be blank")
        return cleaned


class FinancialRecordInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    record_type: Literal["cash_sale", "credit_sale", "expense"]
    amount_minor: int = Field(gt=0, le=MAX_AMOUNT_MINOR)
    currency_code: str = Field(pattern="^[A-Z]{3}$")
    occurred_on: date
    customer_reference: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=500)


class CreditRepaymentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_minor: int = Field(gt=0, le=MAX_AMOUNT_MINOR)
    received_on: date
    note: str | None = Field(default=None, max_length=500)


def _fingerprint(payload: BaseModel) -> str:
    encoded = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _record_response(record: FinancialRecord, *, replayed: bool = False) -> dict[str, object]:
    return {
        "id": str(record.id),
        "business_id": str(record.business_id),
        "record_type": record.record_type,
        "amount_minor": record.amount_minor,
        "currency_code": record.currency_code,
        "occurred_on": record.occurred_on.isoformat(),
        "customer_reference": record.customer_reference,
        "category": record.category,
        "note": record.note,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "replayed": replayed,
    }


def _repayment_response(repayment: CreditRepayment, *, replayed: bool = False) -> dict[str, object]:
    return {
        "id": str(repayment.id),
        "business_id": str(repayment.business_id),
        "credit_record_id": str(repayment.credit_record_id),
        "amount_minor": repayment.amount_minor,
        "currency_code": repayment.currency_code,
        "received_on": repayment.received_on.isoformat(),
        "note": repayment.note,
        "created_at": repayment.created_at.isoformat() if repayment.created_at else None,
        "replayed": replayed,
    }


def _write_audit_event(
    session: Session,
    *,
    business_id: uuid.UUID,
    actor: str,
    action: str,
    target_type: str,
    target_id: uuid.UUID,
    request_id: str | None,
) -> None:
    session.add(
        AuditEvent(
            business_id=business_id,
            actor_subject=actor,
            action=action,
            target_type=target_type,
            target_id=str(target_id),
            request_id=request_id,
        )
    )


def create_app() -> FastAPI:
    """Create the BankReady API application."""
    application = FastAPI(
        title="BankReady API",
        description=(
            "API for organising small-business financial records and "
            "preparing evidence-backed readiness information."
        ),
        version="0.2.0",
    )

    @application.get("/healthz", tags=["operations"])
    def health_check() -> dict[str, str]:
        """Report process health; this endpoint does not assert database readiness."""
        return {"status": "ok"}

    @application.get("/auth/me", tags=["authentication"])
    def read_current_user(
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    ) -> dict[str, str | None]:
        """Return minimal identity information from a verified Clerk session."""
        return {"subject": current_user.subject, "session_id": current_user.session_id}

    @application.post(
        "/businesses",
        tags=["businesses"],
        status_code=status.HTTP_201_CREATED,
    )
    def create_business(
        payload: BusinessInput,
        request: Request,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
    ) -> dict[str, str]:
        """Create a business and atomically grant its verified creator the owner role."""
        if session.bind is not None and session.bind.dialect.name == "postgresql":
            session.execute(
                text("SELECT set_config('app.user_subject', :subject, true)"),
                {"subject": current_user.subject},
            )
        business = Business(
            name=payload.name,
            currency=payload.currency,
            created_by=current_user.subject,
        )
        try:
            session.add(business)
            session.flush()
            session.refresh(business)
            membership = BusinessMembership(
                business_id=business.id,
                user_subject=current_user.subject,
                role="owner",
            )
            session.add(membership)
            session.flush()
            _write_audit_event(
                session,
                business_id=business.id,
                actor=current_user.subject,
                action="business.created",
                target_type="business",
                target_id=business.id,
                request_id=request.headers.get("X-Request-ID", "")[:100] or None,
            )
            session.flush()
            result = {
                "id": str(business.id),
                "name": business.name,
                "currency": business.currency,
                "role": membership.role,
                "created_at": business.created_at.isoformat() if business.created_at else "",
            }
            session.commit()
            return result
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="Business could not be created") from exc
        except Exception:
            session.rollback()
            raise

    @application.get("/businesses", tags=["businesses"])
    def list_my_businesses(
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
    ) -> dict[str, object]:
        """List only businesses with a membership for the verified Clerk subject."""
        if session.bind is not None and session.bind.dialect.name == "postgresql":
            session.execute(
                text("SELECT set_config('app.user_subject', :subject, true)"),
                {"subject": current_user.subject},
            )
        rows = session.execute(
            select(Business, BusinessMembership.role)
            .join(BusinessMembership, BusinessMembership.business_id == Business.id)
            .where(BusinessMembership.user_subject == current_user.subject)
            .order_by(Business.name.asc(), Business.id.asc())
        ).all()
        return {
            "items": [
                {
                    "id": str(business.id),
                    "name": business.name,
                    "currency": business.currency,
                    "role": role,
                }
                for business, role in rows
            ],
            "count": len(rows),
        }

    @application.get("/businesses/{business_id}/access", tags=["businesses"])
    def read_business_access(
        business_id: uuid.UUID,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
    ) -> dict[str, str]:
        """Confirm current BankReady membership; never trust client-supplied roles."""
        membership = require_business_access(
            session,
            business_id=business_id,
            authenticated_user_subject=current_user.subject,
        )
        return {"business_id": str(business_id), "role": membership.role}

    @application.post(
        "/businesses/{business_id}/financial-records",
        tags=["financial records"],
        status_code=status.HTTP_201_CREATED,
    )
    def create_financial_record(
        business_id: uuid.UUID,
        payload: FinancialRecordInput,
        request: Request,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
        idempotency_key: Annotated[
            str, Header(alias="Idempotency-Key", min_length=8, max_length=100)
        ],
    ) -> dict[str, object]:
        """Create one financial event with an atomic audit event and retry protection."""
        require_business_access(
            session,
            business_id=business_id,
            authenticated_user_subject=current_user.subject,
            allowed_roles=WRITER_ROLES,
        )
        fingerprint = _fingerprint(payload)
        existing = session.scalar(
            select(FinancialRecord).where(
                FinancialRecord.business_id == business_id,
                FinancialRecord.created_by == current_user.subject,
                FinancialRecord.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            if existing.request_fingerprint != fingerprint:
                raise HTTPException(
                    status_code=409, detail="Idempotency key was already used for another request"
                )
            return _record_response(existing, replayed=True)

        business = session.get(Business, business_id)
        if business is None:
            raise HTTPException(status_code=404, detail="Business not found")
        if payload.currency_code != business.currency:
            raise HTTPException(
                status_code=422, detail="Currency must match the business operating currency"
            )

        record = FinancialRecord(
            business_id=business_id,
            record_type=payload.record_type,
            amount_minor=payload.amount_minor,
            currency_code=payload.currency_code,
            occurred_on=payload.occurred_on,
            customer_reference=payload.customer_reference,
            category=payload.category,
            note=payload.note,
            created_by=current_user.subject,
            idempotency_key=idempotency_key,
            request_fingerprint=fingerprint,
        )
        try:
            session.add(record)
            session.flush()
            session.refresh(record)
            response_data = _record_response(record)
            _write_audit_event(
                session,
                business_id=business_id,
                actor=current_user.subject,
                action=f"financial_record.created.{payload.record_type}",
                target_type="financial_record",
                target_id=record.id,
                request_id=request.headers.get("X-Request-ID", "")[:100] or None,
            )
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(
                status_code=409, detail="Duplicate or conflicting financial record submission"
            ) from exc
        except Exception:
            session.rollback()
            raise
        return response_data

    @application.get("/businesses/{business_id}/financial-records", tags=["financial records"])
    def list_financial_records(
        business_id: uuid.UUID,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
        limit: int = 100,
    ) -> dict[str, object]:
        """List the most recent financial events for an authorised business."""
        require_business_access(
            session, business_id=business_id, authenticated_user_subject=current_user.subject
        )
        if limit < 1 or limit > 200:
            raise HTTPException(status_code=422, detail="limit must be between 1 and 200")
        records = session.scalars(
            select(FinancialRecord)
            .where(FinancialRecord.business_id == business_id)
            .order_by(FinancialRecord.occurred_on.desc(), FinancialRecord.created_at.desc())
            .limit(limit)
        ).all()
        return {"items": [_record_response(item) for item in records], "count": len(records)}

    @application.post(
        "/businesses/{business_id}/credit-sales/{credit_record_id}/repayments",
        tags=["financial records"],
        status_code=status.HTTP_201_CREATED,
    )
    def create_credit_repayment(
        business_id: uuid.UUID,
        credit_record_id: uuid.UUID,
        payload: CreditRepaymentInput,
        request: Request,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
        idempotency_key: Annotated[
            str, Header(alias="Idempotency-Key", min_length=8, max_length=100)
        ],
    ) -> dict[str, object]:
        """Record a repayment without counting it as a second sale or overpaying a receivable."""
        require_business_access(
            session,
            business_id=business_id,
            authenticated_user_subject=current_user.subject,
            allowed_roles=WRITER_ROLES,
        )
        fingerprint = _fingerprint(payload)
        existing = session.scalar(
            select(CreditRepayment).where(
                CreditRepayment.business_id == business_id,
                CreditRepayment.created_by == current_user.subject,
                CreditRepayment.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            if (
                existing.credit_record_id != credit_record_id
                or existing.request_fingerprint != fingerprint
            ):
                raise HTTPException(
                    status_code=409, detail="Idempotency key was already used for another request"
                )
            return _repayment_response(existing, replayed=True)

        credit_sale = session.scalar(
            select(FinancialRecord)
            .where(
                FinancialRecord.id == credit_record_id,
                FinancialRecord.business_id == business_id,
                FinancialRecord.record_type == "credit_sale",
            )
            .with_for_update()
        )
        if credit_sale is None:
            raise HTTPException(status_code=404, detail="Credit sale not found")
        paid_minor = session.scalar(
            select(func.coalesce(func.sum(CreditRepayment.amount_minor), 0)).where(
                CreditRepayment.business_id == business_id,
                CreditRepayment.credit_record_id == credit_record_id,
            )
        )
        outstanding_minor = credit_sale.amount_minor - int(paid_minor or 0)
        if payload.amount_minor > outstanding_minor:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "Repayment exceeds outstanding balance",
                    "outstanding_minor": outstanding_minor,
                },
            )

        repayment = CreditRepayment(
            business_id=business_id,
            credit_record_id=credit_record_id,
            amount_minor=payload.amount_minor,
            currency_code=credit_sale.currency_code,
            received_on=payload.received_on,
            note=payload.note,
            created_by=current_user.subject,
            idempotency_key=idempotency_key,
            request_fingerprint=fingerprint,
        )
        try:
            session.add(repayment)
            session.flush()
            session.refresh(repayment)
            response_data = _repayment_response(repayment)
            _write_audit_event(
                session,
                business_id=business_id,
                actor=current_user.subject,
                action="credit_repayment.created",
                target_type="credit_repayment",
                target_id=repayment.id,
                request_id=request.headers.get("X-Request-ID", "")[:100] or None,
            )
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(
                status_code=409, detail="Duplicate or conflicting repayment submission"
            ) from exc
        except Exception:
            session.rollback()
            raise
        return response_data

    @application.get("/businesses/{business_id}/financial-summary", tags=["financial records"])
    def read_financial_summary(
        business_id: uuid.UUID,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
    ) -> dict[str, object]:
        """Return deterministic lifetime totals, keeping credit repayments separate from sales."""
        require_business_access(
            session, business_id=business_id, authenticated_user_subject=current_user.subject
        )
        records = session.scalars(
            select(FinancialRecord).where(FinancialRecord.business_id == business_id)
        ).all()
        repayments = session.scalars(
            select(CreditRepayment).where(CreditRepayment.business_id == business_id)
        ).all()
        cash_sales = sum(r.amount_minor for r in records if r.record_type == "cash_sale")
        credit_sales = sum(r.amount_minor for r in records if r.record_type == "credit_sale")
        expenses = sum(r.amount_minor for r in records if r.record_type == "expense")
        repayments_received = sum(r.amount_minor for r in repayments)
        return {
            "business_id": str(business_id),
            "currency_code": records[0].currency_code if records else None,
            "cash_sales_minor": cash_sales,
            "credit_sales_minor": credit_sales,
            "sales_total_minor": cash_sales + credit_sales,
            "expenses_minor": expenses,
            "repayments_received_minor": repayments_received,
            "cash_received_minor": cash_sales + repayments_received,
            "outstanding_customer_credit_minor": credit_sales - repayments_received,
            "source_record_count": len(records),
            "repayment_count": len(repayments),
        }

    return application


app = create_app()
