import base64
import binascii
import csv
import hashlib
import io
import json
import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import (
    AuditEvent,
    Business,
    BusinessMembership,
    CreditRepayment,
    FinancialRecord,
    FinancialRecordAdjustment,
)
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


class FinancialRecordAdjustmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["correct", "void"]
    reason: str = Field(min_length=3, max_length=500)
    record_type: Literal["cash_sale", "credit_sale", "expense"] | None = None
    amount_minor: int | None = Field(default=None, gt=0, le=MAX_AMOUNT_MINOR)
    occurred_on: date | None = None
    customer_reference: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, max_length=80)
    note: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalise_reason(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 3:
            raise ValueError("A meaningful correction reason is required")
        return cleaned


class CreditRepaymentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_minor: int = Field(gt=0, le=MAX_AMOUNT_MINOR)
    received_on: date
    note: str | None = Field(default=None, max_length=500)


def _fingerprint(payload: BaseModel) -> str:
    encoded = json.dumps(payload.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _lock_financial_record(
    session: Session, *, business_id: uuid.UUID, record_id: uuid.UUID
) -> None:
    """Serialize mutations without granting the runtime role UPDATE access."""
    if session.bind is not None and session.bind.dialect.name == "postgresql":
        session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
            {"lock_key": f"bankready:financial-record:{business_id}:{record_id}"},
        )



HISTORY_BATCH_SIZE = 500


def _encode_record_cursor(record: FinancialRecord) -> str:
    value = f"{record.occurred_on.isoformat()}~{record.id}"
    return base64.urlsafe_b64encode(value.encode("ascii")).decode("ascii").rstrip("=")


def _decode_record_cursor(value: str) -> tuple[date, uuid.UUID]:
    try:
        padded = value + ("=" * (-len(value) % 4))
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("ascii")
        date_value, record_id = decoded.split("~", 1)
        return date.fromisoformat(date_value), uuid.UUID(record_id)
    except (ValueError, UnicodeDecodeError, binascii.Error) as exc:
        raise HTTPException(status_code=422, detail="Invalid financial-record cursor") from exc


def _iter_record_batches(session: Session, *, business_id: uuid.UUID):
    """Yield bounded, keyset-paged source-record batches in stable UUID order."""
    last_id: uuid.UUID | None = None
    while True:
        statement = select(FinancialRecord).where(FinancialRecord.business_id == business_id)
        if last_id is not None:
            statement = statement.where(FinancialRecord.id > last_id)
        batch = session.scalars(
            statement.order_by(FinancialRecord.id.asc()).limit(HISTORY_BATCH_SIZE)
        ).all()
        if not batch:
            break
        yield batch
        last_id = batch[-1].id


def _iter_repayment_batches(session: Session, *, business_id: uuid.UUID):
    """Yield bounded, keyset-paged repayment batches in stable UUID order."""
    last_id: uuid.UUID | None = None
    while True:
        statement = select(CreditRepayment).where(CreditRepayment.business_id == business_id)
        if last_id is not None:
            statement = statement.where(CreditRepayment.id > last_id)
        batch = session.scalars(
            statement.order_by(CreditRepayment.id.asc()).limit(HISTORY_BATCH_SIZE)
        ).all()
        if not batch:
            break
        yield batch
        last_id = batch[-1].id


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


def _latest_adjustments(
    session: Session, *, business_id: uuid.UUID, record_ids: list[uuid.UUID]
) -> dict[uuid.UUID, FinancialRecordAdjustment]:
    if not record_ids:
        return {}
    rows = session.scalars(
        select(FinancialRecordAdjustment)
        .where(
            FinancialRecordAdjustment.business_id == business_id,
            FinancialRecordAdjustment.financial_record_id.in_(record_ids),
        )
        .order_by(
            FinancialRecordAdjustment.financial_record_id,
            FinancialRecordAdjustment.revision_number.desc(),
        )
    ).all()
    latest: dict[uuid.UUID, FinancialRecordAdjustment] = {}
    for row in rows:
        latest.setdefault(row.financial_record_id, row)
    return latest


def _effective_values(
    record: FinancialRecord, adjustment: FinancialRecordAdjustment | None
) -> dict[str, object]:
    if adjustment is None:
        return {
            "record_type": record.record_type,
            "amount_minor": record.amount_minor,
            "occurred_on": record.occurred_on,
            "customer_reference": record.customer_reference,
            "category": record.category,
            "note": record.note,
            "status": "active",
        }
    if adjustment.action == "void":
        return {
            "record_type": record.record_type,
            "amount_minor": record.amount_minor,
            "occurred_on": record.occurred_on,
            "customer_reference": record.customer_reference,
            "category": record.category,
            "note": record.note,
            "status": "void",
        }
    return {
        "record_type": adjustment.replacement_record_type,
        "amount_minor": adjustment.replacement_amount_minor,
        "occurred_on": adjustment.replacement_occurred_on,
        "customer_reference": adjustment.replacement_customer_reference,
        "category": adjustment.replacement_category,
        "note": adjustment.replacement_note,
        "status": "corrected",
    }


def _effective_record_response(
    record: FinancialRecord, adjustment: FinancialRecordAdjustment | None
) -> dict[str, object]:
    original = _record_response(record)
    effective = _effective_values(record, adjustment)
    original["original"] = {
        "record_type": record.record_type,
        "amount_minor": record.amount_minor,
        "occurred_on": record.occurred_on.isoformat(),
        "customer_reference": record.customer_reference,
        "category": record.category,
        "note": record.note,
    }
    original.update(
        {
            **effective,
            "occurred_on": effective["occurred_on"].isoformat(),
            "adjustment_id": str(adjustment.id) if adjustment else None,
            "adjustment_reason": adjustment.reason if adjustment else None,
            "revision_number": adjustment.revision_number if adjustment else 0,
        }
    )
    return original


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

    @application.post(
        "/businesses/{business_id}/financial-records/{record_id}/adjustments",
        tags=["financial records"],
        status_code=status.HTTP_201_CREATED,
    )
    def adjust_financial_record(
        business_id: uuid.UUID,
        record_id: uuid.UUID,
        payload: FinancialRecordAdjustmentInput,
        request: Request,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
        idempotency_key: Annotated[
            str, Header(alias="Idempotency-Key", min_length=8, max_length=100)
        ],
    ) -> dict[str, object]:
        """Append a correction or void without mutating the source financial event."""
        require_business_access(
            session,
            business_id=business_id,
            authenticated_user_subject=current_user.subject,
            allowed_roles=WRITER_ROLES,
        )
        if payload.action == "void" and any(
            value is not None
            for value in (
                payload.record_type,
                payload.amount_minor,
                payload.occurred_on,
                payload.customer_reference,
                payload.category,
                payload.note,
            )
        ):
            raise HTTPException(
                status_code=422, detail="Void adjustments cannot include replacement values"
            )
        fingerprint = _fingerprint(payload)
        replay = session.scalar(
            select(FinancialRecordAdjustment).where(
                FinancialRecordAdjustment.business_id == business_id,
                FinancialRecordAdjustment.actor_subject == current_user.subject,
                FinancialRecordAdjustment.idempotency_key == idempotency_key,
            )
        )
        if replay is not None:
            if replay.financial_record_id != record_id or replay.request_fingerprint != fingerprint:
                raise HTTPException(
                    status_code=409, detail="Idempotency key was already used for another request"
                )
            return {
                "id": str(replay.id),
                "financial_record_id": str(record_id),
                "action": replay.action,
                "revision_number": replay.revision_number,
                "replayed": True,
            }

        _lock_financial_record(session, business_id=business_id, record_id=record_id)
        record = session.scalar(
            select(FinancialRecord).where(
                FinancialRecord.id == record_id,
                FinancialRecord.business_id == business_id,
            )
        )
        if record is None:
            raise HTTPException(status_code=404, detail="Financial record not found")

        # Re-check after acquiring the source-row lock so concurrent retries replay
        # the committed adjustment rather than racing on the revision constraint.
        replay = session.scalar(
            select(FinancialRecordAdjustment).where(
                FinancialRecordAdjustment.business_id == business_id,
                FinancialRecordAdjustment.actor_subject == current_user.subject,
                FinancialRecordAdjustment.idempotency_key == idempotency_key,
            )
        )
        if replay is not None:
            if replay.financial_record_id != record_id or replay.request_fingerprint != fingerprint:
                raise HTTPException(
                    status_code=409, detail="Idempotency key was already used for another request"
                )
            return {
                "id": str(replay.id),
                "financial_record_id": str(record_id),
                "action": replay.action,
                "revision_number": replay.revision_number,
                "replayed": True,
            }

        previous = session.scalar(
            select(FinancialRecordAdjustment)
            .where(
                FinancialRecordAdjustment.business_id == business_id,
                FinancialRecordAdjustment.financial_record_id == record_id,
            )
            .order_by(FinancialRecordAdjustment.revision_number.desc())
            .limit(1)
        )
        if previous is not None and previous.action == "void":
            raise HTTPException(status_code=409, detail="A voided record cannot be adjusted again")

        paid_minor = int(
            session.scalar(
                select(func.coalesce(func.sum(CreditRepayment.amount_minor), 0)).where(
                    CreditRepayment.business_id == business_id,
                    CreditRepayment.credit_record_id == record_id,
                )
            )
            or 0
        )
        replacement = None
        if payload.action == "correct":
            if (
                payload.record_type is None
                or payload.amount_minor is None
                or payload.occurred_on is None
            ):
                raise HTTPException(
                    status_code=422,
                    detail="A correction must provide record_type, amount_minor and occurred_on",
                )
            if payload.record_type != record.record_type:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Record type is immutable; correct the amount, date or "
                        "descriptive fields instead"
                    ),
                )
            if payload.record_type == "credit_sale":
                if payload.amount_minor < paid_minor:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            "Corrected credit-sale amount cannot be below "
                            "repayments already received"
                        ),
                    )
                earliest_repayment = session.scalar(
                    select(func.min(CreditRepayment.received_on)).where(
                        CreditRepayment.business_id == business_id,
                        CreditRepayment.credit_record_id == record_id,
                    )
                )
                if earliest_repayment is not None and payload.occurred_on > earliest_repayment:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            "Corrected credit-sale date cannot be after "
                            "a repayment already received"
                        ),
                    )
            replacement = {
                "record_type": payload.record_type,
                "amount_minor": payload.amount_minor,
                "occurred_on": payload.occurred_on,
                "customer_reference": payload.customer_reference,
                "category": payload.category,
                "note": payload.note,
            }
        elif paid_minor:
            raise HTTPException(
                status_code=409,
                detail="A credit sale with repayments cannot be voided; resolve repayments first",
            )

        revision_number = (previous.revision_number if previous else 0) + 1
        adjustment = FinancialRecordAdjustment(
            business_id=business_id,
            financial_record_id=record_id,
            revision_number=revision_number,
            action=payload.action,
            reason=payload.reason,
            actor_subject=current_user.subject,
            idempotency_key=idempotency_key,
            request_fingerprint=fingerprint,
            **(
                {
                    "replacement_record_type": replacement["record_type"],
                    "replacement_amount_minor": replacement["amount_minor"],
                    "replacement_occurred_on": replacement["occurred_on"],
                    "replacement_customer_reference": replacement["customer_reference"],
                    "replacement_category": replacement["category"],
                    "replacement_note": replacement["note"],
                }
                if replacement
                else {}
            ),
        )
        try:
            session.add(adjustment)
            session.flush()
            _write_audit_event(
                session,
                business_id=business_id,
                actor=current_user.subject,
                action=(
                    "financial_record.corrected"
                    if payload.action == "correct"
                    else "financial_record.voided"
                ),
                target_type="financial_record",
                target_id=record_id,
                request_id=request.headers.get("X-Request-ID", "")[:100] or None,
            )
            session.flush()
            response = {
                "id": str(adjustment.id),
                "financial_record_id": str(record_id),
                "action": adjustment.action,
                "revision_number": adjustment.revision_number,
                "replayed": False,
            }
            session.commit()
            return response
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(
                status_code=409, detail="Conflicting financial-record adjustment"
            ) from exc
        except Exception:
            session.rollback()
            raise

    @application.get("/businesses/{business_id}/financial-records", tags=["financial records"])
    def list_financial_records(
        business_id: uuid.UUID,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
        limit: int = 100,
        cursor: str | None = None,
    ) -> dict[str, object]:
        """List a stable page of ledger events; pass next_cursor to continue."""
        require_business_access(
            session, business_id=business_id, authenticated_user_subject=current_user.subject
        )
        if limit < 1 or limit > 200:
            raise HTTPException(status_code=422, detail="limit must be between 1 and 200")
        statement = select(FinancialRecord).where(
            FinancialRecord.business_id == business_id
        )
        if cursor:
            cursor_date, cursor_id = _decode_record_cursor(cursor)
            statement = statement.where(
                or_(
                    FinancialRecord.occurred_on < cursor_date,
                    and_(
                        FinancialRecord.occurred_on == cursor_date,
                        FinancialRecord.id < cursor_id,
                    ),
                )
            )
        records = session.scalars(
            statement.order_by(
                FinancialRecord.occurred_on.desc(), FinancialRecord.id.desc()
            ).limit(limit + 1)
        ).all()
        has_more = len(records) > limit
        page = records[:limit]
        adjustments = _latest_adjustments(
            session, business_id=business_id, record_ids=[item.id for item in page]
        )
        return {
            "items": [_effective_record_response(item, adjustments.get(item.id)) for item in page],
            "count": len(page),
            "next_cursor": _encode_record_cursor(page[-1]) if has_more and page else None,
        }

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

        _lock_financial_record(session, business_id=business_id, record_id=credit_record_id)
        credit_sale = session.scalar(
            select(FinancialRecord).where(
                FinancialRecord.id == credit_record_id,
                FinancialRecord.business_id == business_id,
                FinancialRecord.record_type == "credit_sale",
            )
        )
        if credit_sale is None:
            raise HTTPException(status_code=404, detail="Credit sale not found")
        latest_adjustment = session.scalar(
            select(FinancialRecordAdjustment)
            .where(
                FinancialRecordAdjustment.business_id == business_id,
                FinancialRecordAdjustment.financial_record_id == credit_record_id,
            )
            .order_by(FinancialRecordAdjustment.revision_number.desc())
            .limit(1)
        )
        effective_credit_sale = _effective_values(credit_sale, latest_adjustment)
        if effective_credit_sale["status"] == "void":
            raise HTTPException(
                status_code=409, detail="A voided credit sale cannot receive repayments"
            )
        if payload.received_on < effective_credit_sale["occurred_on"]:
            raise HTTPException(
                status_code=422,
                detail="Repayment date cannot be before the effective credit-sale date",
            )
        paid_minor = session.scalar(
            select(func.coalesce(func.sum(CreditRepayment.amount_minor), 0)).where(
                CreditRepayment.business_id == business_id,
                CreditRepayment.credit_record_id == credit_record_id,
            )
        )
        outstanding_minor = int(effective_credit_sale["amount_minor"]) - int(paid_minor or 0)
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
        cash_sales = credit_sales = expenses = 0
        source_count = active_count = voided_count = 0
        currency_codes: set[str] = set()
        for batch in _iter_record_batches(session, business_id=business_id):
            adjustments = _latest_adjustments(
                session, business_id=business_id, record_ids=[item.id for item in batch]
            )
            for record in batch:
                source_count += 1
                currency_codes.add(record.currency_code)
                effective = _effective_values(record, adjustments.get(record.id))
                if effective["status"] == "void":
                    voided_count += 1
                    continue
                active_count += 1
                amount = int(effective["amount_minor"])
                if effective["record_type"] == "cash_sale":
                    cash_sales += amount
                elif effective["record_type"] == "credit_sale":
                    credit_sales += amount
                elif effective["record_type"] == "expense":
                    expenses += amount
        repayments_received = repayment_count = 0
        for batch in _iter_repayment_batches(session, business_id=business_id):
            repayment_count += len(batch)
            repayments_received += sum(item.amount_minor for item in batch)
        return {
            "business_id": str(business_id),
            "currency_code": next(iter(currency_codes)) if len(currency_codes) == 1 else None,
            "cash_sales_minor": cash_sales,
            "credit_sales_minor": credit_sales,
            "sales_total_minor": cash_sales + credit_sales,
            "expenses_minor": expenses,
            "repayments_received_minor": repayments_received,
            "cash_received_minor": cash_sales + repayments_received,
            "outstanding_customer_credit_minor": credit_sales - repayments_received,
            "source_record_count": source_count,
            "active_record_count": active_count,
            "voided_record_count": voided_count,
            "repayment_count": repayment_count,
        }

    @application.get(
        "/businesses/{business_id}/financial-summary/period",
        tags=["financial records"],
    )
    def read_period_financial_summary(
        business_id: uuid.UUID,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, object]:
        """Summarise activity in an inclusive date range and receivables as of its end."""
        require_business_access(
            session, business_id=business_id, authenticated_user_subject=current_user.subject
        )
        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=422, detail="start_date must not be after end_date")

        # Resolve corrections in bounded record batches before applying date filters:
        # a correction may move an event into or out of the requested period.
        cash_sales = credit_sales = expenses = 0
        period_record_count = 0
        credit_balance = 0
        currencies: set[str] = set()
        for batch in _iter_record_batches(session, business_id=business_id):
            adjustments = _latest_adjustments(
                session, business_id=business_id, record_ids=[item.id for item in batch]
            )
            for record in batch:
                currencies.add(record.currency_code)
                effective = _effective_values(record, adjustments.get(record.id))
                event_date = effective["occurred_on"]
                if effective["status"] == "void":
                    continue
                amount = int(effective["amount_minor"])
                if end_date is None or event_date <= end_date:
                    if effective["record_type"] == "credit_sale":
                        credit_balance += amount
                if (
                    (start_date is None or event_date >= start_date)
                    and (end_date is None or event_date <= end_date)
                ):
                    period_record_count += 1
                    if effective["record_type"] == "cash_sale":
                        cash_sales += amount
                    elif effective["record_type"] == "credit_sale":
                        credit_sales += amount
                    elif effective["record_type"] == "expense":
                        expenses += amount

        period_repayments_minor = 0
        period_repayment_count = 0
        all_repayments_as_of = 0
        for batch in _iter_repayment_batches(session, business_id=business_id):
            for repayment in batch:
                if end_date is None or repayment.received_on <= end_date:
                    all_repayments_as_of += repayment.amount_minor
                if (
                    (start_date is None or repayment.received_on >= start_date)
                    and (end_date is None or repayment.received_on <= end_date)
                ):
                    period_repayments_minor += repayment.amount_minor
                    period_repayment_count += 1
        credit_balance -= all_repayments_as_of

        return {
            "business_id": str(business_id),
            "currency_code": next(iter(currencies)) if len(currencies) == 1 else None,
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
            "cash_sales_minor": cash_sales,
            "credit_sales_minor": credit_sales,
            "sales_total_minor": cash_sales + credit_sales,
            "expenses_minor": expenses,
            "repayments_received_minor": period_repayments_minor,
            "cash_received_minor": cash_sales + period_repayments_minor,
            "outstanding_customer_credit_minor": credit_balance,
            "source_record_count": period_record_count,
            "repayment_count": period_repayment_count,
            "balance_as_of": end_date.isoformat() if end_date else "latest recorded activity",
        }

    @application.get(
        "/businesses/{business_id}/financial-records/export.csv",
        tags=["financial records"],
    )
    def export_financial_records_csv(
        business_id: uuid.UUID,
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        session: Annotated[Session, Depends(get_session)],
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> Response:
        """Export dated ledger activity; escape spreadsheet formula-leading text cells."""
        require_business_access(
            session, business_id=business_id, authenticated_user_subject=current_user.subject
        )
        if start_date and end_date and start_date > end_date:
            raise HTTPException(status_code=422, detail="start_date must not be after end_date")


        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(
            [
                "date",
                "event_type",
                "amount_minor",
                "currency_code",
                "linked_credit_record_id",
                "customer_reference",
                "category",
                "note",
                "record_status",
                "adjustment_reason",
            ]
        )

        def safe_cell(value: object) -> object:
            if value is None:
                return ""
            text_value = str(value)
            probe = text_value.lstrip()
            if (probe and ord(probe[0]) < 32) or probe.startswith(("=", "+", "-", "@")):
                return "'" + text_value
            return text_value

        rows = []
        for batch in _iter_record_batches(session, business_id=business_id):
            adjustments = _latest_adjustments(
                session, business_id=business_id, record_ids=[item.id for item in batch]
            )
            for record in batch:
                adjustment = adjustments.get(record.id)
                effective = _effective_values(record, adjustment)
                event_date = effective["occurred_on"]
                if effective["status"] == "void":
                    continue
                if start_date and event_date < start_date:
                    continue
                if end_date and event_date > end_date:
                    continue
                rows.append(
                    (
                        event_date.isoformat(),
                        str(effective["record_type"]),
                        int(effective["amount_minor"]),
                        record.currency_code,
                        "",
                        effective["customer_reference"],
                        effective["category"],
                        effective["note"],
                        effective["status"],
                        adjustment.reason if adjustment else "",
                    )
                )
        for batch in _iter_repayment_batches(session, business_id=business_id):
            for repayment in batch:
                if start_date and repayment.received_on < start_date:
                    continue
                if end_date and repayment.received_on > end_date:
                    continue
                rows.append(
                    (
                        repayment.received_on.isoformat(),
                        "credit_repayment",
                        repayment.amount_minor,
                        repayment.currency_code,
                        str(repayment.credit_record_id),
                        "",
                        "",
                        repayment.note,
                        "posted",
                        "",
                    )
                )
        rows.sort(key=lambda row: (row[0], row[1], row[4]))
        for row in rows:
            writer.writerow([safe_cell(value) for value in row])

        return Response(
            content="\ufeff" + output.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="bankready-financial-records.csv"',
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    return application


app = create_app()
