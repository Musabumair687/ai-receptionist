import binascii
import json
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, or_


def paginate(db, statement, model, filters, scope, *, newest=True):
    context = json.dumps(
        [scope, filters.model_dump(mode="json", exclude={"limit", "cursor"})], sort_keys=True
    )
    fingerprint = sha256(context.encode()).hexdigest()
    if filters.cursor:
        try:
            key, timestamp, identity = json.loads(urlsafe_b64decode(filters.cursor))
            moment, record_id = datetime.fromisoformat(timestamp), UUID(identity)
            if key != fingerprint or moment.utcoffset() is None:
                raise ValueError
        except (ValueError, TypeError, AttributeError, binascii.Error):
            raise HTTPException(422, detail="Invalid cursor for this list and filters") from None
        later = model.created_at < moment if newest else model.created_at > moment
        statement = statement.where(
            or_(later, and_(model.created_at == moment, model.id > record_id))
        )

    order = model.created_at.desc() if newest else model.created_at.asc()
    rows = db.scalars(statement.order_by(order, model.id).limit(filters.limit + 1)).all()
    items = rows[:filters.limit]
    cursor = None
    if len(rows) > filters.limit:
        last = items[-1]
        cursor = urlsafe_b64encode(
            json.dumps([fingerprint, last.created_at.isoformat(), str(last.id)]).encode()
        ).decode()
    return {"items": items, "next_cursor": cursor}
