"""Provision the first owner using an interactive deployment prompt."""

import argparse
from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password
from app.database.session import database_sessions
from app.models import Clinic, User
from app.schemas.auth import validate_new_password
from app.schemas.clinic import validate_currency, validate_timezone


def provision_owner(
    db: Session, *, email: str, display_name: str, password: str,
    clinic_name: str | None, timezone: str, currency: str | None,
) -> None:
    # Serialize first-owner provisioning, including when the clinic row is absent.
    db.execute(text("SELECT pg_advisory_xact_lock(5418703103)"))
    clinic = db.scalar(select(Clinic))
    if clinic is None:
        if not clinic_name or not clinic_name.strip() or not currency:
            raise ValueError("Provide --clinic-name and --currency when bootstrapping a new clinic")
        clinic = Clinic(
            name=clinic_name.strip(), timezone=validate_timezone(timezone),
            currency=validate_currency(currency),
        )
        db.add(clinic)
        db.flush()

    owners = db.scalars(select(User).where(User.role == "owner")).all()
    if any(owner.password_hash is not None for owner in owners):
        raise ValueError("An owner has already been provisioned")
    existing = db.scalar(select(User).where(User.email == email))
    if existing and (
        existing.role != "owner" or existing.archived_at is not None or existing.clinic_id != clinic.id
    ):
        raise ValueError("The email is assigned to an account that cannot be bootstrapped")
    if owners and (existing is None or len(owners) != 1):
        raise ValueError("Use the existing owner email, or reconcile multiple legacy owners first")

    if existing is None:
        existing = User(clinic_id=clinic.id, email=email, display_name=display_name, role="owner")
        db.add(existing)
    existing.password_hash = hash_password(validate_new_password(password))
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--clinic-name")
    parser.add_argument("--timezone", default="UTC")
    parser.add_argument("--currency")
    args = parser.parse_args()

    settings = Settings()
    if not settings.database_url:
        parser.error("DATABASE_URL is required")
    try:
        email = TypeAdapter(EmailStr).validate_python(args.email).lower()
    except ValidationError:
        parser.error("Enter a valid owner email")
    display_name = args.display_name.strip()
    if not display_name:
        parser.error("Provide a nonblank display name")
    password = getpass("Owner password: ")
    if password != getpass("Confirm owner password: "):
        parser.error("Passwords do not match")
    try:
        with database_sessions(settings.database_url.get_secret_value()) as factory:
            with factory() as db:
                provision_owner(
                    db, email=email, display_name=display_name, password=password,
                    clinic_name=args.clinic_name, timezone=args.timezone, currency=args.currency,
                )
    except ValueError as exc:
        parser.error(str(exc))
    print("Owner provisioned.")


if __name__ == "__main__":
    main()
