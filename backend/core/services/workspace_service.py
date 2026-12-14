
from datetime import datetime, timezone

from pymongo import ASCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.mongo import get_mongo_database


def utc_now():
    return datetime.now(timezone.utc)


def ensure_workspace_indexes(db=None):
    if db is None:
        db = get_mongo_database()

    db["personal_workspaces"].create_index(
        [("user_id", ASCENDING)],
        unique=True,
        name="unique_personal_workspace_user",
    )

    db["company_workspaces"].create_index(
        [("organization_id", ASCENDING)],
        unique=True,
        name="unique_company_workspace_organization",
    )


def get_or_create_personal_workspace(user_id):
    db = get_mongo_database()

    # Thống nhất user_id dạng string với JWT và users collection.
    user_id = str(user_id)

    ensure_workspace_indexes(db)

    now = utc_now()

    try:
        workspace = db["personal_workspaces"].find_one_and_update(
            {"user_id": user_id},
            {
                "$setOnInsert": {
                    "user_id": user_id,
                    "name": "Personal Workspace",
                    "type": "personal",
                    "status": "active",
                    "created_at": now,
                },
                "$set": {
                    "updated_at": now,
                },
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )

        return workspace

    except DuplicateKeyError:
        # Xử lý trường hợp hai request tạo workspace đồng thời.
        workspace = db["personal_workspaces"].find_one({
            "user_id": user_id,
        })

        if workspace:
            return workspace

        raise


def serialize_personal_workspace(workspace):
    return {
        "id": str(workspace["_id"]),
        "user_id": workspace["user_id"],
        "name": workspace["name"],
        "type": workspace["type"],
        "status": workspace.get("status", "active"),
        "created_at": (
            workspace["created_at"].isoformat()
            if workspace.get("created_at")
            else None
        ),
        "updated_at": (
            workspace["updated_at"].isoformat()
            if workspace.get("updated_at")
            else None
        ),
    }
