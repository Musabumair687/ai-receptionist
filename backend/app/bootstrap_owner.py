"""Provision the first owner using an interactive deployment prompt."""

import argparse
from getpass import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password
from app.database.session import database_sessions, parse_database_url
from app.models import Clinic, User
from app.schemas.auth import validate_new_password
from app.schemas.clinic import validate_currency, validate_timezone


def provision_owner(
    db: Session, *, email: str, display_name: str, password: str,
    clinic_name: str | None, timezone: str, currency: str | None,
    allow_short_local_password: bool = False,
) -> None:
    if allow_short_local_password:
        if not 4 <= len(password) <= 128:
            raise ValueError("Local owner password must contain 4 to 128 characters")
    else:
        validate_new_password(password)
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
    existing.password_hash = hash_password(password)
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--clinic-name")
    parser.add_argument("--timezone", default="UTC")
    parser.add_argument("--currency")
    parser.add_argument("--allow-short-local-password", action="store_true",
                        help="Allow 4–128 characters for a disposable local development owner")
    args = parser.parse_args()

    settings = Settings()
    if not settings.database_url:
        parser.error("DATABASE_URL is required")
    database_url = settings.database_url.get_secret_value()
    if args.allow_short_local_password and (
        settings.app_env != "development"
        or settings.auth_browser_origin not in {"http://localhost:3000", "http://127.0.0.1:3000"}
        or parse_database_url(database_url).host not in {"localhost", "127.0.0.1", "::1"}
    ):
        parser.error("Short passwords require local development and a loopback database")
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
        with database_sessions(database_url) as factory:
            with factory() as db:
                provision_owner(
                    db, email=email, display_name=display_name, password=password,
                    clinic_name=args.clinic_name, timezone=args.timezone, currency=args.currency,
                    allow_short_local_password=args.allow_short_local_password,
                )
    except ValueError as exc:
        parser.error(str(exc))
    print("Owner provisioned.")


if __name__ == "__main__":
    main()
