
from datetime import datetime, timezone
import re

from pymongo import ASCENDING
from pymongo.errors import DuplicateKeyError

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.permissions.jwt_auth import jwt_required
from core.mongo import get_mongo_database

from core.services.membership_service import (
    ensure_membership_indexes,
    build_membership,
    record_membership_history,
    user_has_active_company,
)


def utc_now():
    return datetime.now(timezone.utc)


# =====================================
# COLLECTIONS
# =====================================

def get_collections(db):
    return {
        "organizations": db["organizations"],
        "personal_workspaces": db["personal_workspaces"],
        "company_workspaces": db["company_workspaces"],
        "memberships": db["memberships"],
    }


# =====================================
# DATABASE INDEXES
# =====================================

def ensure_organization_indexes(db):
    collections = get_collections(db)

    # Organization
    collections["organizations"].create_index(
        [("slug", ASCENDING)],
        unique=True,
        name="unique_organization_slug",
        partialFilterExpression={
            "slug": {"$type": "string"}
        },
    )

    collections["organizations"].create_index(
        [("owner_id", ASCENDING)],
        name="organization_owner",
    )

    # Personal Workspace
    collections["personal_workspaces"].create_index(
        [("user_id", ASCENDING)],
        unique=True,
        name="unique_personal_workspace",
        partialFilterExpression={
            "user_id": {"$type": "string"}
        },
    )

    # Company Workspace
    collections["company_workspaces"].create_index(
        [("organization_id", ASCENDING)],
        unique=True,
        name="unique_company_workspace",
        partialFilterExpression={
            "organization_id": {"$type": "objectId"}
        },
    )

    # Membership indexes
    ensure_membership_indexes(db)


# =====================================
# PERSONAL WORKSPACE
# =====================================

def create_personal_workspace(db, user_id):
    collection = db["personal_workspaces"]

    existing = collection.find_one({
        "user_id": str(user_id)
    })

    if existing:
        return existing

    now = utc_now()

    workspace = {
        "user_id": str(user_id),
        "name": "Personal Workspace",
        "type": "personal",
        "created_at": now,
        "updated_at": now,
    }

    try:
        result = collection.insert_one(workspace)

        return collection.find_one({
            "_id": result.inserted_id
        })

    except DuplicateKeyError:
        # Xử lý trường hợp hai request tạo cùng lúc
        return collection.find_one({
            "user_id": str(user_id)
        })


# =====================================
# SLUG
# =====================================

def _slugify(value):
    slug = re.sub(
        r"[^a-z0-9]+",
        "-",
        value.lower()
    ).strip("-")

    return slug or "organization"


# =====================================
# SERIALIZERS
# =====================================

def serialize_organization(item):
    created_at = item.get("created_at")

    return {
        "id": str(item["_id"]),
        "name": item.get("name", ""),
        "slug": item.get("slug", ""),
        "owner_id": str(item.get("owner_id", "")),
        "status": item.get("status", "active"),
        "created_at": (
            created_at.isoformat()
            if hasattr(created_at, "isoformat")
            else None
        ),
    }


# =====================================
# ORGANIZATION API
# =====================================

@api_view(["GET", "POST"])
@jwt_required
def organizations(request):

    db = get_mongo_database()

    ensure_organization_indexes(db)

    user_id = str(request.current_user["_id"])

    # =================================
    # GET ORGANIZATIONS
    # =================================

    if request.method == "GET":

        memberships = list(
            db["memberships"].find({
                "user_id": user_id,
                "status": "active",
            })
        )

        organization_ids = [
            item["organization_id"]
            for item in memberships
        ]

        organization_list = list(
            db["organizations"].find({
                "_id": {
                    "$in": organization_ids
                },
            })
        )

        personal = create_personal_workspace(
            db,
            user_id
        )

        return Response({
            "success": True,

            "personal_workspace": {
                "id": str(personal["_id"]),
                "name": personal["name"],
                "type": personal["type"],
            },

            "organizations": [
                serialize_organization(item)
                for item in organization_list
            ],
        })

    # =================================
    # POST - CREATE ORGANIZATION
    # =================================

    if user_has_active_company(db, user_id):
        return Response(
            {
                "success": False,
                "message": (
                    "Bạn đã thuộc một tổ chức đang hoạt động. "
                    "Không thể tạo thêm tổ chức mới."
                ),
            },
            status=status.HTTP_409_CONFLICT,
        )

    name = request.data.get("name", "")

    if not isinstance(name, str):
        return Response(
            {
                "success": False,
                "message": "Tên tổ chức không hợp lệ.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    name = name.strip()

    if len(name) < 2 or len(name) > 150:
        return Response(
            {
                "success": False,
                "message": "Tên tổ chức phải từ 2 đến 150 ký tự.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Generate slug
    base_slug = _slugify(name)

    slug = base_slug
    suffix = 1

    while db["organizations"].find_one({
        "slug": slug
    }):
        suffix += 1
        slug = f"{base_slug}-{suffix}"

    now = utc_now()

    organization = {
        "name": name,
        "slug": slug,
        "owner_id": user_id,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }

    try:
        # Create organization
        result = db["organizations"].insert_one(
            organization
        )

        organization_id = result.inserted_id

        # Create owner membership
        owner_membership = build_membership(
            organization_id=organization_id,
            user_id=user_id,
            role="owner",
            user_email=request.current_user.get("email", ""),
            user_full_name=request.current_user.get("full_name", ""),
        )

        mem_ins = db["memberships"].insert_one(
            owner_membership
        )

        # Record membership history
        record_membership_history(
            db=db,
            organization_id=organization_id,
            membership_id=mem_ins.inserted_id,
            user_id=user_id,
            target_email=request.current_user.get("email", ""),
            action="joined",
            actor_id=user_id,
            new_role="owner",
            new_status="active",
            note="Khởi tạo tổ chức với vai trò Owner",
        )

        # Create company workspace
        db["company_workspaces"].insert_one({
            "organization_id": organization_id,
            "name": f"{name} Workspace",
            "type": "company",
            "description": "",
            "logo_url": "",
            "created_at": now,
            "updated_at": now,
        })

        organization["_id"] = organization_id

        return Response(
            {
                "success": True,
                "message": "Tạo tổ chức thành công.",
                "organization": serialize_organization(
                    organization
                ),
            },
            status=status.HTTP_201_CREATED,
        )

    except DuplicateKeyError:
        return Response(
            {
                "success": False,
                "message": "Tổ chức hoặc Workspace đã tồn tại.",
            },
            status=status.HTTP_409_CONFLICT,
        )
