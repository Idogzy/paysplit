from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models import ProviderEvent, SalaryAccount, SalaryPayment
from services.split_executions import execute_salary_split


def parse_paid_at(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Invalid payment date")

    try:
        result = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError:
        result = datetime.strptime(
            value,
            "%d/%m/%Y %I:%M:%S %p"
        )

    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)

    return result


async def process_salary_payment(
    db: AsyncSession,
    event_data: dict
) -> str:

    transaction_reference = event_data.get("transactionReference")

    if not transaction_reference:
        raise ValueError("Missing transaction reference")

    payment_status = event_data.get("paymentStatus")

    if payment_status != "PAID":
        return "ignored"

    if event_data.get("currency") != "NGN":
        raise ValueError("Unsupported payment currency")

    try:
        amount = Decimal(str(event_data["amountPaid"]))
        amount_kobo = amount * 100
    except (KeyError, InvalidOperation, TypeError, ValueError):
        raise ValueError("Invalid payment amount")

    if not amount_kobo.is_finite() or amount_kobo <= 0:
        raise ValueError("Payment amount must be positive")

    if amount_kobo != amount_kobo.to_integral_value():
        raise ValueError("Payment amount has invalid precision")

    destination = (
        event_data.get("destinationAccountInformation")
        or event_data.get("accountDetails")
        or {}
    )

    account_number = destination.get("accountNumber")

    product = event_data.get("product") or {}
    provider_account_id = product.get("reference")

    if not account_number and not provider_account_id:
        raise ValueError("Missing destination account information")

    conditions = []

    if account_number:
        conditions.append(
            SalaryAccount.account_number == account_number
        )

    if provider_account_id:
        conditions.append(
            SalaryAccount.provider_account_id == provider_account_id
        )

    account_result = await db.execute(
        select(SalaryAccount).where(
            SalaryAccount.provider == "monnify",
            SalaryAccount.is_active.is_(True),
            or_(*conditions)
        )
    )

    matching_accounts = account_result.scalars().all()

    if not matching_accounts:
        raise ValueError("Salary account not found")

    if len(matching_accounts) > 1:
        raise ValueError("Payment matches multiple salary accounts")

    salary_account = matching_accounts[0]

    try:
        paid_at = parse_paid_at(event_data["paidOn"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Invalid payment date")

    provider_reference = str(transaction_reference)

    existing_result = await db.execute(
        select(SalaryPayment).where(
            SalaryPayment.provider_reference == provider_reference
        )
    )

    existing_payment = existing_result.scalar_one_or_none()

    if existing_payment:
        await execute_salary_split(db, existing_payment.id)
        return "duplicate"

    event = ProviderEvent(
        provider="monnify",
        event_id=provider_reference,
        event_type="SUCCESSFUL_TRANSACTION",
        payload={
            "transactionReference": provider_reference,
            "paymentReference": event_data.get("paymentReference"),
            "amountPaid": str(amount),
            "currency": "NGN",
            "paymentStatus": "PAID"
        },
        status="processed",
        processed_at=datetime.now(timezone.utc)
    )

    payment = SalaryPayment(
        user_id=salary_account.user_id,
        salary_account_id=salary_account.id,
        provider_reference=provider_reference,
        amount_kobo=int(amount_kobo),
        currency="NGN",
        status="confirmed",
        paid_at=paid_at
    )

    db.add_all([event, payment])

    try:
        await db.commit()
        await db.refresh(payment)

    except IntegrityError:
        await db.rollback()

        existing_result = await db.execute(
            select(SalaryPayment).where(
                SalaryPayment.provider_reference == provider_reference
            )
        )

        existing_payment = existing_result.scalar_one_or_none()

        if existing_payment:
            await execute_salary_split(db, existing_payment.id)
            return "duplicate"

        raise ValueError("Could not safely record salary payment")

    except Exception:
        await db.rollback()
        raise

    await execute_salary_split(db, payment.id)

    return "processed"