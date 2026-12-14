from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc)


def create_notification(db, *, user_id: str, organization_id: str | None = None,
                        kind: str, title: str, content: str) -> dict:
    doc = {
        "user_id": str(user_id),
        "organization_id": str(organization_id) if organization_id else None,
        "kind": kind,
        "title": title,
        "content": content,
        "is_read": False,
        "created_at": utc_now(),
    }
    result = db["notifications"].insert_one(doc)
    doc["_id"] = result.inserted_id
    return doc
