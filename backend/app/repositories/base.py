from uuid import UUID

from sqlalchemy.orm import Session

from app.database.base import Base


class BaseRepository[Model: Base]:
    """Model access through a caller-managed session."""

    def __init__(self, session: Session, model: type[Model]) -> None:
        self.session = session
        self.model = model

    def get(self, record_id: UUID) -> Model | None:
        return self.session.get(self.model, record_id)

    def add(self, record: Model) -> None:
        self.session.add(record)
