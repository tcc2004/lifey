
from datetime import datetime, timezone

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from core.mongo import get_mongo_database


def utc_now():
    return datetime.now(timezone.utc)


def get_workspace_collections():
    db = get_mongo_database()
    return {
        "organizations": db["organizations"],
        "memberships": db["memberships"],
        "workspaces": db["company_workspaces"],
    }


def parse_organization_id(organization_id):
    if not ObjectId.is_valid(organization_id):
        raise ValueError("Organization ID không hợp lệ.")

    return ObjectId(organization_id)


def get_active_membership(organization_id, user_id):
    collections = get_workspace_collections()

    return collections["memberships"].find_one({
        "organization_id": organization_id,
        "user_id": str(user_id),
        "status": "active",
    })


def serialize_workspace(workspace):
    if not workspace:
        return None

    return {
        "id": str(workspace["_id"]),
        "organization_id": str(workspace["organization_id"]),
        "name": workspace.get("name", ""),
        "type": workspace.get("type", "company"),
        "description": workspace.get("description", ""),
        "logo_url": workspace.get("logo_url", ""),
        "created_at": workspace["created_at"].isoformat(),
        "updated_at": workspace["updated_at"].isoformat(),
    }


def get_company_workspace(organization_id, user_id):
    collections = get_workspace_collections()

    org_id = parse_organization_id(organization_id)

    organization = collections["organizations"].find_one({
        "_id": org_id,
        "status": "active",
    })

    if not organization:
        raise LookupError("Không tìm thấy tổ chức.")

    membership = get_active_membership(org_id, user_id)

    if not membership:
        raise PermissionError("Bạn không có quyền truy cập tổ chức này.")

    workspace = collections["workspaces"].find_one({
        "organization_id": org_id,
    })

    if not workspace:
        raise LookupError("Company Workspace chưa được khởi tạo.")

    return workspace, membership


def update_company_workspace(organization_id, user_id, data):
    collections = get_workspace_collections()

    org_id = parse_organization_id(organization_id)

    organization = collections["organizations"].find_one({
        "_id": org_id,
        "status": "active",
    })

    if not organization:
        raise LookupError("Không tìm thấy tổ chức.")

    membership = get_active_membership(org_id, user_id)

    if not membership:
        raise PermissionError("Bạn không có quyền truy cập tổ chức này.")

    if membership.get("role") != "owner":
        raise PermissionError("Chỉ Owner mới được cập nhật Workspace.")

    allowed_fields = {"name", "description", "logo_url"}
    update_data = {
        key: str(value).strip()
        for key, value in data.items()
        if key in allowed_fields and value is not None
    }

    if "name" in update_data and len(update_data["name"]) < 2:
        raise ValueError("Tên Workspace phải có ít nhất 2 ký tự.")

    if "description" in update_data and len(update_data["description"]) > 1000:
        raise ValueError("Mô tả không được vượt quá 1000 ký tự.")

    if "logo_url" in update_data and len(update_data["logo_url"]) > 500:
        raise ValueError("Logo URL không được vượt quá 500 ký tự.")

    if not update_data:
        raise ValueError("Không có dữ liệu hợp lệ để cập nhật.")

    update_data["updated_at"] = utc_now()

    workspace = collections["workspaces"].find_one_and_update(
        {"organization_id": org_id},
        {"$set": update_data},
        return_document=ReturnDocument.AFTER,
    )

    if not workspace:
        raise LookupError("Company Workspace chưa được khởi tạo.")

    return workspace
