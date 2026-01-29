from __future__ import annotations

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from .config import Settings


def get_mongo_db(settings: Settings) -> Database:
    """
    Return a MongoDB Database handle.

    Note: MongoClient is thread-safe and intended to be long-lived; for this small
    assessment app we keep it module-scoped.
    """
    client = MongoClient(settings.mongo_uri)
    return client[settings.mongo_db_name]


def ensure_indexes(db: Database) -> None:
    """
    Create indexes needed for correctness:
    - Prevent duplicates for the same logical event.
    - Allow efficient sorting by timestamp for the UI.
    """
    events = db["events"]

    # "No duplicate events": treat (request_id, action) as the unique identity.
    events.create_index(
        [("request_id", ASCENDING), ("action", ASCENDING)],
        unique=True,
        name="uniq_request_id_action",
    )
    events.create_index([("timestamp", DESCENDING)], name="ts_desc")

