import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.core.mail import send_mail

from bson import ObjectId
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError

from core.permissions.rbac import (
    ROLE_HIERARCHY,
    ROLE_LABELS,
    ROLE_PERMISSIONS,
    has_permission,
)
from core.services.notification_service import create_notification

MEMBERSHIP_STATUSES = {
    "pending",
    "active",
    "suspended",
    "inactive",
    "rejected",
}

MEMBERSHIP_ROLES = set(ROLE_HIERARCHY.keys())


def utc_now():
    return datetime.now(timezone.utc)


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def ensure_membership_indexes(db):
    memberships = db["memberships"]
    memberships.create_index(
        [("organization_id", ASCENDING), ("user_id", ASCENDING)],
        unique=True,
        name="unique_org_user_membership",
    )
    memberships.create_index(
        [("user_id", ASCENDING), ("status", ASCENDING)],
        unique=True,
        partialFilterExpression={"status": "active"},
        name="unique_active_company_per_user",
    )
    memberships.create_index(
        [("organization_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
        name="org_membership_list",
    )

    invitations = db["organization_invitations"]
    invitations.create_index(
        [("token_hash", ASCENDING)],
        unique=True,
        name="unique_invitation_token_hash",
    )
    invitations.create_index(
        [("email", ASCENDING), ("status", ASCENDING)],
        name="invitation_email_status",
    )
    invitations.create_index(
        [("organization_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
        name="invitation_org_status",
    )

    history = db["membership_history"]
    history.create_index(
        [("organization_id", ASCENDING), ("created_at", DESCENDING)],
        name="membership_history_by_org",
    )
    history.create_index(
        [("user_id", ASCENDING), ("created_at", DESCENDING)],
        name="membership_history_by_user",
    )


def record_membership_history(
    db,
    *,
    organization_id: ObjectId,
    membership_id: str | None,
    user_id: str,
    target_email: str,
    action: str,
    actor_id: str,
    old_role: str | None = None,
    new_role: str | None = None,
    old_status: str | None = None,
    new_status: str | None = None,
    note: str = "",
):
    db["membership_history"].insert_one({
        "organization_id": organization_id,
        "membership_id": str(membership_id) if membership_id else None,
        "user_id": str(user_id),
        "target_email": (target_email or "").strip().lower(),
        "action": action,
        "old_role": old_role,
        "new_role": new_role,
        "old_status": old_status,
        "new_status": new_status,
        "actor_id": str(actor_id),
        "note": note,
        "created_at": utc_now(),
    })


def user_has_active_company(db, user_id: str, exclude_org_id: ObjectId | None = None) -> bool:
    query = {
        "user_id": str(user_id),
        "status": "active",
    }
    if exclude_org_id is not None:
        query["organization_id"] = {"$ne": exclude_org_id}
    return db["memberships"].find_one(query) is not None


def build_membership(
    organization_id: ObjectId,
    user_id: str,
    role: str = "employee",
    invited_by: str | None = None,
    user_email: str = "",
    user_full_name: str = "",
):
    if role not in MEMBERSHIP_ROLES:
        raise ValueError("Vai trò thành viên không hợp lệ.")
    now = utc_now()
    return {
        "organization_id": organization_id,
        "user_id": str(user_id),
        "user_email": (user_email or "").strip().lower(),
        "user_full_name": user_full_name or "",
        "role": role,
        "status": "active",
        "invited_by": str(invited_by) if invited_by else None,
        "accepted_at": now,
        "joined_at": now,
        "left_at": None,
        "left_reason": None,
        "created_at": now,
        "updated_at": now,
    }


def serialize_membership(item: dict) -> dict:
    return {
        "id": str(item["_id"]),
        "organization_id": str(item["organization_id"]),
        "user_id": str(item["user_id"]),
        "email": item.get("user_email", ""),
        "full_name": item.get("user_full_name", ""),
        "role": item.get("role", "employee"),
        "role_label": ROLE_LABELS.get(item.get("role", "employee"), item.get("role")),
        "status": item.get("status", "active"),
        "joined_at": item["joined_at"].isoformat() if item.get("joined_at") else None,
        "left_at": item["left_at"].isoformat() if item.get("left_at") else None,
        "left_reason": item.get("left_reason"),
        "updated_at": item["updated_at"].isoformat() if item.get("updated_at") else None,
    }

def _ensure_utc(dt):
    if dt is None:
        return None
    if getattr(dt, "tzinfo", None) is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
def serialize_invitation(item: dict) -> dict:
    now = utc_now()
    effective_status = item.get("status", "pending")
    expires_at = _ensure_utc(item.get("expires_at"))
    responded_at = _ensure_utc(item.get("responded_at"))
    created_at = _ensure_utc(item.get("created_at"))

    if effective_status == "pending" and expires_at and expires_at <= now:
        effective_status = "expired"

    return {
        "id": str(item["_id"]),
        "organization_id": str(item["organization_id"]),
        "organization_name": item.get("organization_name", ""),
        "email": item.get("email", ""),
        "role": item.get("role", "employee"),
        "role_label": ROLE_LABELS.get(item.get("role", "employee"), item.get("role")),
        "status": effective_status,
        "invited_by": item.get("invited_by"),
        "expires_at": expires_at.isoformat() if expires_at else None,
        "responded_at": responded_at.isoformat() if responded_at else None,
        "created_at": created_at.isoformat() if created_at else None,
    }


def serialize_history(item: dict) -> dict:
    return {
        "id": str(item["_id"]),
        "organization_id": str(item["organization_id"]),
        "user_id": item.get("user_id", ""),
        "email": item.get("target_email", ""),
        "action": item.get("action", ""),
        "old_role": item.get("old_role"),
        "new_role": item.get("new_role"),
        "old_status": item.get("old_status"),
        "new_status": item.get("new_status"),
        "actor_id": item.get("actor_id", ""),
        "note": item.get("note", ""),
        "created_at": item["created_at"].isoformat() if item.get("created_at") else None,
    }


def invite_member_by_email(
    db,
    *,
    org: dict,
    actor_membership: dict,
    email: str,
    role: str,
    expires_days: int = 7,
) -> dict:
    ensure_membership_indexes(db)
    actor_id = str(actor_membership["user_id"])
    actor_role = actor_membership.get("role")

    if not has_permission(actor_role, "members.invite"):
        raise PermissionError("Bạn không có quyền mời thành viên.")

    if role not in MEMBERSHIP_ROLES or role == "owner":
        raise ValueError("Vai trò lời mời không hợp lệ (không thể mời trực tiếp vai trò Owner).")

    clean_email = (email or "").strip().lower()
    if not clean_email or "@" not in clean_email:
        raise ValueError("Email mời không hợp lệ.")

    org_id = org["_id"]
    invited_user = db["users"].find_one({"email": clean_email})
    invited_user_id = str(invited_user["_id"]) if invited_user else None

    if invited_user_id:
        existing_mem = db["memberships"].find_one({
            "organization_id": org_id,
            "user_id": invited_user_id,
        })
        if existing_mem and existing_mem.get("status") == "active":
            raise ValueError("Người dùng này đã là thành viên đang hoạt động của công ty.")
        if user_has_active_company(db, invited_user_id, exclude_org_id=org_id):
            raise ValueError("Người dùng này hiện đang thuộc một công ty hoạt động khác.")

    now = utc_now()
    existing_pending = db["organization_invitations"].find_one({
        "organization_id": org_id,
        "email": clean_email,
        "status": "pending",
        "expires_at": {"$gt": now},
    })
    if existing_pending:
        raise ValueError("Đã có lời mời đang chờ phản hồi cho email này.")

    raw_token = secrets.token_urlsafe(32)
    expires_at = now + timedelta(days=max(1, min(expires_days, 30)))

    doc = {
        "organization_id": org_id,
        "organization_name": org.get("name", ""),
        "email": clean_email,
        "invited_user_id": invited_user_id,
        "role": role,
        "token_hash": _hash_token(raw_token),
        "status": "pending",
        "invited_by": actor_id,
        "responded_by": None,
        "responded_at": None,
        "expires_at": expires_at,
        "created_at": now,
        "updated_at": now,
    }
    res = db["organization_invitations"].insert_one(doc)
    doc["_id"] = res.inserted_id

    record_membership_history(
        db,
        organization_id=org_id,
        membership_id=None,
        user_id=invited_user_id or "",
        target_email=clean_email,
        action="invited",
        actor_id=actor_id,
        new_role=role,
        note=f"Mời tham gia với vai trò {ROLE_LABELS.get(role, role)}",
    )

    serialized = serialize_invitation(doc)
    serialized["invite_token"] = raw_token
    if invited_user_id:
        create_notification(
            db,
            user_id=invited_user_id,
            organization_id=str(org_id),
            kind="invitation",
            title="Bạn có lời mời tham gia tổ chức",
            content=f"{org.get('name', 'Một tổ chức')} mời bạn với vai trò {ROLE_LABELS.get(role, role)}.",
        )
    try:
        send_mail(
            f"LIFEY - Lời mời tham gia {org.get('name', 'tổ chức')}",
            (
                f"Bạn được mời tham gia tổ chức {org.get('name', 'LIFEY')} "
                f"với vai trò {ROLE_LABELS.get(role, role)}.\n\n"
                "Đăng nhập LIFEY, mở mục Tổ chức và chấp nhận lời mời trong danh sách."
            ),
            settings.DEFAULT_FROM_EMAIL,
            [clean_email],
            fail_silently=False,
        )
        serialized["email_sent"] = True
    except Exception:
        serialized["email_sent"] = False
        serialized["email_delivery_warning"] = "Lời mời đã lưu trong hệ thống, nhưng chưa gửi được email."
    return serialized


def list_user_invitations(db, user: dict) -> list[dict]:
    ensure_membership_indexes(db)
    email = (user.get("email") or "").strip().lower()
    user_id = str(user["_id"])
    now = utc_now()

    db["organization_invitations"].update_many(
        {"email": email, "status": "pending", "expires_at": {"$lte": now}},
        {"$set": {"status": "expired", "updated_at": now}},
    )

    items = list(
        db["organization_invitations"]
        .find({"$or": [{"email": email}, {"invited_user_id": user_id}]})
        .sort("created_at", DESCENDING)
    )
    return [serialize_invitation(item) for item in items]


def respond_to_invitation(db, *, invitation_id: str, user: dict, accept: bool) -> dict:
    ensure_membership_indexes(db)

    if not ObjectId.is_valid(invitation_id):
        raise ValueError("Invitation ID không hợp lệ.")

    inv_oid = ObjectId(invitation_id)
    inv = db["organization_invitations"].find_one({"_id": inv_oid})
    if not inv:
        raise LookupError("Không tìm thấy lời mời.")

    user_email = (user.get("email") or "").strip().lower()
    user_id = str(user["_id"])
    if inv.get("email") != user_email and inv.get("invited_user_id") != user_id:
        raise PermissionError("Bạn không có quyền phản hồi lời mời này.")

    now = utc_now()
    if inv.get("status") != "pending":
        raise ValueError("Lời mời này không còn ở trạng thái chờ xử lý.")

    expires_at = _ensure_utc(inv.get("expires_at"))
    if expires_at and expires_at <= now:
        db["organization_invitations"].update_one(
            {"_id": inv_oid},
            {"$set": {"status": "expired", "updated_at": now}},
        )
        raise ValueError("Lời mời đã hết hạn.")

    org = db["organizations"].find_one({"_id": inv["organization_id"], "status": "active"})
    if not org:
        raise LookupError("Tổ chức không còn tồn tại hoặc không hoạt động.")

    if not accept:
        db["organization_invitations"].update_one(
            {"_id": inv_oid},
            {"$set": {
                "status": "rejected",
                "responded_by": user_id,
                "responded_at": now,
                "updated_at": now,
            }},
        )
        record_membership_history(
            db,
            organization_id=org["_id"],
            membership_id=None,
            user_id=user_id,
            target_email=user_email,
            action="invitation_rejected",
            actor_id=user_id,
            old_role=inv.get("role"),
            note="Từ chối lời mời tham gia tổ chức",
        )
        if inv.get("invited_by"):
            create_notification(
                db,
                user_id=inv["invited_by"],
                organization_id=str(org["_id"]),
                kind="invitation",
                title="Lời mời tham gia đã bị từ chối",
                content=f"{user_email} đã từ chối lời mời tham gia {org.get('name', 'tổ chức')}.",
            )
        return {"status": "rejected", "organization_id": str(org["_id"])}

    # Chấp nhận: kiểm tra ràng buộc mỗi tài khoản chỉ thuộc 1 công ty đang hoạt động
    if user_has_active_company(db, user_id, exclude_org_id=org["_id"]):
        raise ValueError(
            "Mỗi tài khoản chỉ được thuộc một công ty đang hoạt động. "
            "Vui lòng rời công ty hiện tại trước khi tham gia công ty mới."
        )

    role = inv.get("role", "employee")
    if role == "owner":
        role = "company_admin"

    existing = db["memberships"].find_one({
        "organization_id": org["_id"],
        "user_id": user_id,
    })

    try:
        if existing:
            old_role = existing.get("role")
            old_status = existing.get("status")
            db["memberships"].update_one(
                {"_id": existing["_id"]},
                {"$set": {
                    "user_email": user_email,
                    "user_full_name": user.get("full_name", ""),
                    "role": role,
                    "status": "active",
                    "invited_by": inv.get("invited_by"),
                    "accepted_at": now,
                    "joined_at": now,
                    "left_at": None,
                    "left_reason": None,
                    "updated_at": now,
                }},
            )
            mem_id = existing["_id"]
        else:
            new_mem = build_membership(
                organization_id=org["_id"],
                user_id=user_id,
                role=role,
                invited_by=inv.get("invited_by"),
                user_email=user_email,
                user_full_name=user.get("full_name", ""),
            )
            ins = db["memberships"].insert_one(new_mem)
            mem_id = ins.inserted_id
            old_role = None
            old_status = None
    except DuplicateKeyError:
        raise ValueError(
            "Tài khoản của bạn đã có một công ty đang hoạt động."
        )

    db["organization_invitations"].update_one(
        {"_id": inv_oid},
        {"$set": {
            "status": "accepted",
            "invited_user_id": user_id,
            "responded_by": user_id,
            "responded_at": now,
            "updated_at": now,
        }},
    )

    record_membership_history(
        db,
        organization_id=org["_id"],
        membership_id=mem_id,
        user_id=user_id,
        target_email=user_email,
        action="joined",
        actor_id=user_id,
        old_role=old_role,
        new_role=role,
        old_status=old_status,
        new_status="active",
        note="Chấp nhận lời mời và tham gia tổ chức",
    )
    create_notification(
        db,
        user_id=user_id,
        organization_id=str(org["_id"]),
        kind="invitation",
        title="Bạn đã tham gia tổ chức",
        content=f"Chào mừng bạn đến {org.get('name', 'tổ chức')} với vai trò {ROLE_LABELS.get(role, role)}.",
    )
    if inv.get("invited_by") and inv["invited_by"] != user_id:
        create_notification(
            db,
            user_id=inv["invited_by"],
            organization_id=str(org["_id"]),
            kind="invitation",
            title="Lời mời đã được chấp nhận",
            content=f"{user_email} đã tham gia {org.get('name', 'tổ chức')}.",
        )

    return {
        "status": "accepted",
        "organization_id": str(org["_id"]),
        "organization_name": org.get("name", ""),
        "role": role,
    }


def cancel_invitation(db, *, org_id: ObjectId, invitation_id: str, actor_id: str) -> None:
    if not ObjectId.is_valid(invitation_id):
        raise ValueError("Invitation ID không hợp lệ.")
    inv_oid = ObjectId(invitation_id)
    inv = db["organization_invitations"].find_one({"_id": inv_oid, "organization_id": org_id})
    if not inv:
        raise LookupError("Không tìm thấy lời mời.")
    if inv.get("status") != "pending":
        raise ValueError("Chỉ có thể hủy lời mời đang ở trạng thái chờ xử lý.")

    now = utc_now()
    db["organization_invitations"].update_one(
        {"_id": inv_oid},
        {"$set": {"status": "cancelled", "updated_at": now}},
    )
    record_membership_history(
        db,
        organization_id=org_id,
        membership_id=None,
        user_id=inv.get("invited_user_id") or "",
        target_email=inv.get("email", ""),
        action="invitation_cancelled",
        actor_id=actor_id,
        old_role=inv.get("role"),
        note="Hủy lời mời đã gửi",
    )


def change_member_role(
    db,
    *,
    org_id: ObjectId,
    actor_membership: dict,
    target_user_id: str,
    new_role: str,
) -> dict:
    actor_id = str(actor_membership["user_id"])
    actor_role = actor_membership.get("role")

    if not has_permission(actor_role, "members.role.change"):
        raise PermissionError("Bạn không có quyền thay đổi vai trò thành viên.")

    if new_role not in MEMBERSHIP_ROLES:
        raise ValueError("Vai trò mới không hợp lệ.")

    if new_role == "owner":
        raise ValueError("Vui lòng sử dụng chức năng Chuyển quyền Owner để gán vai trò Owner.")

    target_mem = db["memberships"].find_one({
        "organization_id": org_id,
        "user_id": str(target_user_id),
    })
    if not target_mem:
        raise LookupError("Không tìm thấy thành viên trong tổ chức.")

    if target_mem.get("role") == "owner":
        raise PermissionError("Không thể đổi vai trò của Owner bằng thao tác thông thường.")

    if actor_role != "owner":
        # Company Admin chỉ quản lý các vai trò thấp hơn cấp của mình
        if ROLE_HIERARCHY.get(target_mem.get("role"), 0) >= ROLE_HIERARCHY.get("company_admin", 50):
            raise PermissionError("Bạn không đủ quyền thay đổi vai trò của thành viên này.")
        if ROLE_HIERARCHY.get(new_role, 0) >= ROLE_HIERARCHY.get("company_admin", 50):
            raise PermissionError("Bạn không thể gán vai trò ngang hoặc cao hơn Company Admin.")

    old_role = target_mem.get("role")
    now = utc_now()
    db["memberships"].update_one(
        {"_id": target_mem["_id"]},
        {"$set": {"role": new_role, "updated_at": now}},
    )

    record_membership_history(
        db,
        organization_id=org_id,
        membership_id=target_mem["_id"],
        user_id=str(target_user_id),
        target_email=target_mem.get("user_email", ""),
        action="role_changed",
        actor_id=actor_id,
        old_role=old_role,
        new_role=new_role,
        old_status=target_mem.get("status"),
        new_status=target_mem.get("status"),
        note=f"Đổi vai trò từ {old_role} sang {new_role}",
    )

    updated = db["memberships"].find_one({"_id": target_mem["_id"]})
    return serialize_membership(updated)


def update_member_status(
    db,
    *,
    org_id: ObjectId,
    actor_membership: dict,
    target_user_id: str,
    target_status: str,
    reason: str = "",
) -> dict:
    actor_id = str(actor_membership["user_id"])
    actor_role = actor_membership.get("role")

    if not has_permission(actor_role, "members.status.manage"):
        raise PermissionError("Bạn không có quyền khóa hoặc kích hoạt thành viên.")

    if target_status not in {"active", "suspended"}:
        raise ValueError("Trạng thái cập nhật chỉ hỗ trợ 'active' hoặc 'suspended'.")

    if str(target_user_id) == actor_id:
        raise ValueError("Bạn không thể tự khóa tài khoản của chính mình.")

    target_mem = db["memberships"].find_one({
        "organization_id": org_id,
        "user_id": str(target_user_id),
    })
    if not target_mem:
        raise LookupError("Không tìm thấy thành viên trong tổ chức.")

    if target_mem.get("role") == "owner":
        raise PermissionError("Không thể khóa hoặc vô hiệu hóa Owner.")

    if target_status == "active" and user_has_active_company(
        db, str(target_user_id), exclude_org_id=org_id
    ):
        raise ValueError(
            "Thành viên này hiện đang có một công ty đang hoạt động khác."
        )

    old_status = target_mem.get("status")
    now = utc_now()
    try:
        db["memberships"].update_one(
            {"_id": target_mem["_id"]},
            {"$set": {"status": target_status, "updated_at": now}},
        )
    except DuplicateKeyError:
        raise ValueError("Mỗi tài khoản chỉ được thuộc một công ty đang hoạt động.")

    action = "suspended" if target_status == "suspended" else "reactivated"
    record_membership_history(
        db,
        organization_id=org_id,
        membership_id=target_mem["_id"],
        user_id=str(target_user_id),
        target_email=target_mem.get("user_email", ""),
        action=action,
        actor_id=actor_id,
        old_role=target_mem.get("role"),
        new_role=target_mem.get("role"),
        old_status=old_status,
        new_status=target_status,
        note=reason or ("Khóa thành viên" if target_status == "suspended" else "Mở khóa thành viên"),
    )

    updated = db["memberships"].find_one({"_id": target_mem["_id"]})
    return serialize_membership(updated)


def leave_organization(db, *, org: dict, membership: dict, reason: str = "") -> dict:
    org_id = org["_id"]
    user_id = str(membership["user_id"])
    role = membership.get("role")

    if role == "owner":
        other_active = db["memberships"].count_documents({
            "organization_id": org_id,
            "status": "active",
            "user_id": {"$ne": user_id},
        })
        if other_active > 0:
            raise ValueError(
                "Bạn đang là Owner của công ty. Vui lòng chuyển quyền Owner cho thành viên khác trước khi rời công ty."
            )

    now = utc_now()
    db["memberships"].update_one(
        {"_id": membership["_id"]},
        {"$set": {
            "status": "inactive",
            "left_at": now,
            "left_reason": (reason or "").strip()[:300] or "Rời khỏi công ty",
            "updated_at": now,
        }},
    )

    record_membership_history(
        db,
        organization_id=org_id,
        membership_id=membership["_id"],
        user_id=user_id,
        target_email=membership.get("user_email", ""),
        action="left",
        actor_id=user_id,
        old_role=role,
        new_role=role,
        old_status=membership.get("status"),
        new_status="inactive",
        note=reason.strip() if reason else "Thành viên tự rời công ty",
    )

    return {"left_at": now.isoformat(), "status": "inactive"}


def transfer_ownership(
    db,
    *,
    org: dict,
    current_owner_membership: dict,
    new_owner_user_id: str,
) -> dict:
    org_id = org["_id"]
    current_owner_id = str(current_owner_membership["user_id"])

    if current_owner_membership.get("role") != "owner":
        raise PermissionError("Chỉ Owner hiện tại mới có quyền chuyển giao quyền sở hữu.")

    if str(new_owner_user_id) == current_owner_id:
        raise ValueError("Bạn đã là Owner của tổ chức này.")

    target_mem = db["memberships"].find_one({
        "organization_id": org_id,
        "user_id": str(new_owner_user_id),
        "status": "active",
    })
    if not target_mem:
        raise LookupError("Thành viên nhận quyền Owner không tồn tại hoặc không ở trạng thái active.")

    now = utc_now()

    db["memberships"].update_one(
        {"_id": target_mem["_id"]},
        {"$set": {"role": "owner", "updated_at": now}},
    )
    db["memberships"].update_one(
        {"_id": current_owner_membership["_id"]},
        {"$set": {"role": "company_admin", "updated_at": now}},
    )
    db["organizations"].update_one(
        {"_id": org_id},
        {"$set": {"owner_id": str(new_owner_user_id), "updated_at": now}},
    )

    record_membership_history(
        db,
        organization_id=org_id,
        membership_id=current_owner_membership["_id"],
        user_id=current_owner_id,
        target_email=current_owner_membership.get("user_email", ""),
        action="ownership_transferred_from",
        actor_id=current_owner_id,
        old_role="owner",
        new_role="company_admin",
        old_status="active",
        new_status="active",
        note=f"Chuyển quyền Owner cho user {new_owner_user_id}",
    )

    record_membership_history(
        db,
        organization_id=org_id,
        membership_id=target_mem["_id"],
        user_id=str(new_owner_user_id),
        target_email=target_mem.get("user_email", ""),
        action="ownership_transferred_to",
        actor_id=current_owner_id,
        old_role=target_mem.get("role"),
        new_role="owner",
        old_status="active",
        new_status="active",
        note=f"Nhận quyền Owner từ user {current_owner_id}",
    )

    return {
        "organization_id": str(org_id),
        "new_owner_id": str(new_owner_user_id),
        "previous_owner_role": "company_admin",
    }


def get_permissions_catalog(role: str) -> dict:
    return {
        "current_role": role,
        "current_role_label": ROLE_LABELS.get(role, role),
        "current_permissions": ROLE_PERMISSIONS.get(role, []),
        "roles": [
            {
                "key": key,
                "label": ROLE_LABELS[key],
                "level": ROLE_HIERARCHY[key],
                "permissions": ROLE_PERMISSIONS[key],
            }
            for key in sorted(ROLE_HIERARCHY.keys(), key=lambda r: -ROLE_HIERARCHY[r])
        ],
    }