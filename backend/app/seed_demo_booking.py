"""Load fictional booking rules and schedules into the opted-in local demo clinic."""

import json
from pathlib import Path

from sqlalchemy import select

from app.core.config import Settings
from app.database.session import database_sessions, parse_database_url
from app.knowledge.__main__ import CORPUS
from app.models import Clinic, Practitioner
from app.repositories.clinic_repository import clinic_for_user
from app.repositories.service_repository import list_services
from app.schemas.booking import BookingRules, PractitionerWrite
from app.schemas.settings import BusinessHours
from app.services.booking_service import save_practitioner


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    settings = Settings()
    clinic_id = settings.receptionist_local_demo_clinic_id
    if settings.app_env != "development" or clinic_id is None or not settings.database_url:
        raise SystemExit("Configure a local demo clinic and development database first.")
    url = settings.database_url.get_secret_value()
    if parse_database_url(url).host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Demo booking schedules require a loopback database.")
    fixture = _load(CORPUS / "clinic/booking_schedule.json")
    catalog = _load(CORPUS / "services/services.json")["services"]
    people = _load(CORPUS / "clinic/practitioners.json")["practitioners"]
    with database_sessions(url) as factory, factory() as db:
        if db.scalar(select(Clinic.id)) != clinic_id:
            raise SystemExit("The database clinic does not match the opted-in demo clinic.")
        clinic = clinic_for_user(db, clinic_id, lock=True)
        names = {row.name: row.id for row in list_services(db, clinic_id, False)}
        service_ids = {row["service_id"]: names[row["name"]] for row in catalog if row["name"] in names}
        if not service_ids:
            raise SystemExit("Load the Aurelia demonstration service catalog first.")
        if not clinic.business_hours:
            clinic.timezone = fixture["timezone"]
            clinic.business_hours = BusinessHours.model_validate(fixture["clinic_hours"]).model_dump(mode="json")
        if not clinic.booking_rules:
            clinic.booking_rules = BookingRules(
                buffer_minutes=15,
                deposit_required_service_ids={
                    service_ids[row["service_id"]] for row in catalog
                    if row["deposit_required"] and row["service_id"] in service_ids
                },
            ).model_dump(mode="json")
        existing = set(db.scalars(select(Practitioner.name).where(Practitioner.clinic_id == clinic_id)))
        for person in people:
            hours = fixture["practitioner_hours"].get(person["practitioner_id"])
            if hours and person["display_name"] not in existing:
                save_practitioner(db, clinic_id, PractitionerWrite(
                    name=person["display_name"], profile=person["bio"],
                    working_hours=BusinessHours.model_validate(hours),
                    service_ids={service_ids[key] for key in person["services_performed"] if key in service_ids},
                ))
        db.commit()
    print("Fictional booking schedules are ready.")


if __name__ == "__main__":
    main()
