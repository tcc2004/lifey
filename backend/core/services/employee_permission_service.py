from datetime import datetime, timezone
from bson import ObjectId
from pymongo import ASCENDING, DESCENDING

from core.permissions.rbac import (
    ALL_PERMISSIONS,
    DEFAULT_ROLE_PERMISSIONS,
    ROLE_HIERARCHY,
    ROLE_LABELS,
    can_user_access_employee_record,
    get_effective_permissions,
)


def utc_now():
    return datetime.now(timezone.utc)


def ensure_employee_permission_indexes(db):
    db["departments"].create_index(
        [("organization_id", ASCENDING), ("code", ASCENDING)],
        unique=True,
        name="unique_org_department_code",
    )
    db["positions"].create_index(
        [("organization_id", ASCENDING), ("code", ASCENDING)],
        unique=True,
        name="unique_org_position_code",
    )
    db["employee_profiles"].create_index(
        [("organization_id", ASCENDING), ("user_id", ASCENDING)],
        unique=True,
        name="unique_org_employee_profile",
    )
    db["org_role_permissions"].create_index(
        [("organization_id", ASCENDING), ("role", ASCENDING)],
        unique=True,
        name="unique_org_role_permissions",
    )
    db["permission_audit_logs"].create_index(
        [("organization_id", ASCENDING), ("created_at", DESCENDING)],
        name="org_permission_audit_desc",
    )


def record_permission_audit(
    db,
    *,
    organization_id: ObjectId,
    target_user_id: str,
    target_role: str | None,
    action: str,
    before: dict,
    after: dict,
    actor_id: str,
):
    db["permission_audit_logs"].insert_one({
        "organization_id": organization_id,
        "target_user_id": str(target_user_id),
        "target_role": target_role,
        "action": action,
        "before": before or {},
        "after": after or {},
        "actor_id": str(actor_id),
        "created_at": utc_now(),
    })


def serialize_department(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "organization_id": str(doc["organization_id"]),
        "code": doc.get("code", ""),
        "name": doc.get("name", ""),
        "description": doc.get("description", ""),
        "manager_user_id": doc.get("manager_user_id"),
        "status": doc.get("status", "active"),
    }


def serialize_position(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "organization_id": str(doc["organization_id"]),
        "code": doc.get("code", ""),
        "name": doc.get("name", ""),
        "level_hint": doc.get("level_hint"),
        "description": doc.get("description", ""),
        "status": doc.get("status", "active"),
    }


def create_department(db, org_id: ObjectId, actor_id: str, data: dict) -> dict:
    ensure_employee_permission_indexes(db)
    code = (data.get("code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    if not code or not name:
        raise ValueError("Mã phòng ban và tên phòng ban là bắt buộc.")

    manager_user_id = (data.get("manager_user_id") or "").strip() or None
    if manager_user_id:
        mem = db["memberships"].find_one({
            "organization_id": org_id,
            "user_id": manager_user_id,
            "status": "active",
        })
        if not mem:
            raise ValueError("Trưởng phòng phải là thành viên đang hoạt động của công ty.")

    now = utc_now()
    doc = {
        "organization_id": org_id,
        "code": code,
        "name": name,
        "description": (data.get("description") or "").strip(),
        "manager_user_id": manager_user_id,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }
    res = db["departments"].insert_one(doc)
    doc["_id"] = res.inserted_id

    record_permission_audit(
        db,
        organization_id=org_id,
        target_user_id=manager_user_id or "",
        target_role=None,
        action="department_created",
        before={},
        after={"department_id": str(res.inserted_id), "code": code, "name": name},
        actor_id=actor_id,
    )
    return serialize_department(doc)


def update_department(db, org_id: ObjectId, dept_id_str: str, actor_id: str, data: dict) -> dict:
    if not ObjectId.is_valid(dept_id_str):
        raise ValueError("Department ID không hợp lệ.")
    dept_oid = ObjectId(dept_id_str)
    existing = db["departments"].find_one({"_id": dept_oid, "organization_id": org_id})
    if not existing:
        raise LookupError("Không tìm thấy phòng ban trong công ty.")

    updates = {}
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if len(name) < 2:
            raise ValueError("Tên phòng ban phải có ít nhất 2 ký tự.")
        updates["name"] = name

    if "description" in data and data["description"] is not None:
        updates["description"] = str(data["description"]).strip()

    if "status" in data and data["status"] in {"active", "inactive"}:
        updates["status"] = data["status"]

    if "manager_user_id" in data:
        mgr_id = (data["manager_user_id"] or "").strip() or None
        if mgr_id:
            mem = db["memberships"].find_one({
                "organization_id": org_id,
                "user_id": mgr_id,
                "status": "active",
            })
            if not mem:
                raise ValueError("Trưởng phòng phải là thành viên active của công ty.")
        updates["manager_user_id"] = mgr_id

    if not updates:
        raise ValueError("Không có dữ liệu hợp lệ để cập nhật.")

    updates["updated_at"] = utc_now()
    db["departments"].update_one({"_id": dept_oid}, {"$set": updates})
    updated = db["departments"].find_one({"_id": dept_oid})

    record_permission_audit(
        db,
        organization_id=org_id,
        target_user_id=updates.get("manager_user_id") or "",
        target_role=None,
        action="department_updated",
        before={k: existing.get(k) for k in updates if k != "updated_at"},
        after={k: updated.get(k) for k in updates if k != "updated_at"},
        actor_id=actor_id,
    )
    return serialize_department(updated)


def create_position(db, org_id: ObjectId, actor_id: str, data: dict) -> dict:
    ensure_employee_permission_indexes(db)
    code = (data.get("code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    if not code or not name:
        raise ValueError("Mã chức vụ và tên chức vụ là bắt buộc.")

    level_hint = (data.get("level_hint") or "").strip() or None
    if level_hint and level_hint not in ROLE_HIERARCHY:
        raise ValueError("Cấp bậc gợi ý không hợp lệ.")

    now = utc_now()
    doc = {
        "organization_id": org_id,
        "code": code,
        "name": name,
        "level_hint": level_hint,
        "description": (data.get("description") or "").strip(),
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }
    res = db["positions"].insert_one(doc)
    doc["_id"] = res.inserted_id

    record_permission_audit(
        db,
        organization_id=org_id,
        target_user_id="",
        target_role=level_hint,
        action="position_created",
        before={},
        after={"position_id": str(res.inserted_id), "code": code, "name": name},
        actor_id=actor_id,
    )
    return serialize_position(doc)


def update_position(db, org_id: ObjectId, pos_id_str: str, actor_id: str, data: dict) -> dict:
    if not ObjectId.is_valid(pos_id_str):
        raise ValueError("Position ID không hợp lệ.")
    pos_oid = ObjectId(pos_id_str)
    existing = db["positions"].find_one({"_id": pos_oid, "organization_id": org_id})
    if not existing:
        raise LookupError("Không tìm thấy chức vụ trong công ty.")

    updates = {}
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if len(name) < 2:
            raise ValueError("Tên chức vụ phải có ít nhất 2 ký tự.")
        updates["name"] = name
    if "description" in data and data["description"] is not None:
        updates["description"] = str(data["description"]).strip()
    if "status" in data and data["status"] in {"active", "inactive"}:
        updates["status"] = data["status"]
    if "level_hint" in data:
        hint = (data["level_hint"] or "").strip() or None
        if hint and hint not in ROLE_HIERARCHY:
            raise ValueError("Cấp bậc gợi ý không hợp lệ.")
        updates["level_hint"] = hint

    if not updates:
        raise ValueError("Không có dữ liệu hợp lệ để cập nhật.")

    updates["updated_at"] = utc_now()
    db["positions"].update_one({"_id": pos_oid}, {"$set": updates})
    updated = db["positions"].find_one({"_id": pos_oid})

    record_permission_audit(
        db,
        organization_id=org_id,
        target_user_id="",
        target_role=updated.get("level_hint"),
        action="position_updated",
        before={k: existing.get(k) for k in updates if k != "updated_at"},
        after={k: updated.get(k) for k in updates if k != "updated_at"},
        actor_id=actor_id,
    )
    return serialize_position(updated)


def _build_employee_record(
    membership: dict,
    profile: dict | None,
    dept_map: dict[str, dict],
    pos_map: dict[str, dict],
) -> dict:
    dept_id = (profile or {}).get("department_id")
    pos_id = (profile or {}).get("position_id")
    dept = dept_map.get(str(dept_id)) if dept_id else None
    pos = pos_map.get(str(pos_id)) if pos_id else None
    role = membership.get("role", "employee")

    return {
        "user_id": str(membership["user_id"]),
        "membership_id": str(membership["_id"]),
        "email": membership.get("user_email", ""),
        "full_name": membership.get("user_full_name", ""),
        "role": role,
        "role_label": ROLE_LABELS.get(role, role),
        "membership_status": membership.get("status", "active"),
        "employee_code": (profile or {}).get("employee_code") or f"EMP-{str(membership['user_id'])[-6:].upper()}",
        "department_id": str(dept_id) if dept_id else None,
        "department_name": dept["name"] if dept else None,
        "position_id": str(pos_id) if pos_id else None,
        "position_name": pos["name"] if pos else None,
        "manager_user_id": (profile or {}).get("manager_user_id"),
        "team_member_ids": (profile or {}).get("team_member_ids") or [],
        "scope_department_ids": (profile or {}).get("scope_department_ids") or [],
        "employment_type": (profile or {}).get("employment_type") or "full_time",
        "work_status": (profile or {}).get("work_status") or (
            "suspended" if membership.get("status") == "suspended" else "working"
        ),
        "hire_date": (profile or {}).get("hire_date") or (
            membership["joined_at"].date().isoformat() if membership.get("joined_at") else None
        ),
        "notes": (profile or {}).get("notes") or "",
    }


def list_scoped_employees(
    db,
    *,
    org_id: ObjectId,
    actor_user_id: str,
    actor_role: str,
    filters: dict | None = None,
) -> list[dict]:
    ensure_employee_permission_indexes(db)
    filters = filters or {}

    memberships = list(db["memberships"].find({"organization_id": org_id}))
    profiles = {
        str(p["user_id"]): p
        for p in db["employee_profiles"].find({"organization_id": org_id})
    }
    dept_map = {
        str(d["_id"]): d
        for d in db["departments"].find({"organization_id": org_id})
    }
    pos_map = {
        str(p["_id"]): p
        for p in db["positions"].find({"organization_id": org_id})
    }

    result = []
    for mem in memberships:
        uid = str(mem["user_id"])
        prof = profiles.get(uid)
        if not can_user_access_employee_record(
            db,
            org_id=org_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            target_user_id=uid,
            target_profile=prof,
        ):
            continue

        rec = _build_employee_record(mem, prof, dept_map, pos_map)

        if filters.get("department_id") and rec["department_id"] != filters["department_id"]:
            continue
        if filters.get("position_id") and rec["position_id"] != filters["position_id"]:
            continue
        if filters.get("role") and rec["role"] != filters["role"]:
            continue
        if filters.get("work_status") and rec["work_status"] != filters["work_status"]:
            continue
        if filters.get("q"):
            q = filters["q"].strip().lower()
            hay = f"{rec['full_name']} {rec['email']} {rec['employee_code']}".lower()
            if q not in hay:
                continue

        result.append(rec)

    return result


def get_employee_detail(
    db,
    *,
    org_id: ObjectId,
    actor_user_id: str,
    actor_role: str,
    target_user_id: str,
) -> dict:
    mem = db["memberships"].find_one({
        "organization_id": org_id,
        "user_id": str(target_user_id),
    })
    if not mem:
        raise LookupError("Không tìm thấy nhân viên trong công ty.")

    prof = db["employee_profiles"].find_one({
        "organization_id": org_id,
        "user_id": str(target_user_id),
    })

    if not can_user_access_employee_record(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        target_user_id=str(target_user_id),
        target_profile=prof,
    ):
        raise PermissionError("Bạn không có quyền xem hồ sơ nhân viên ngoài phạm vi quản lý.")

    dept_map = {str(d["_id"]): d for d in db["departments"].find({"organization_id": org_id})}
    pos_map = {str(p["_id"]): p for p in db["positions"].find({"organization_id": org_id})}
    return _build_employee_record(mem, prof, dept_map, pos_map)


def update_employee_profile(
    db,
    *,
    org_id: ObjectId,
    actor_id: str,
    target_user_id: str,
    data: dict,
) -> dict:
    ensure_employee_permission_indexes(db)
    mem = db["memberships"].find_one({
        "organization_id": org_id,
        "user_id": str(target_user_id),
    })
    if not mem:
        raise LookupError("Không tìm thấy thành viên trong công ty.")

    existing = db["employee_profiles"].find_one({
        "organization_id": org_id,
        "user_id": str(target_user_id),
    }) or {}

    before_snapshot = {
        "employee_code": existing.get("employee_code"),
        "department_id": existing.get("department_id"),
        "position_id": existing.get("position_id"),
        "manager_user_id": existing.get("manager_user_id"),
        "team_member_ids": existing.get("team_member_ids") or [],
        "scope_department_ids": existing.get("scope_department_ids") or [],
        "employment_type": existing.get("employment_type") or "full_time",
        "work_status": existing.get("work_status") or "working",
        "hire_date": existing.get("hire_date"),
        "notes": existing.get("notes") or "",
    }

    updates = dict(before_snapshot)

    if "employee_code" in data and data["employee_code"] is not None:
        code = str(data["employee_code"]).strip().upper()
        if not code:
            raise ValueError("Mã nhân viên không được rỗng.")
        updates["employee_code"] = code

    if "department_id" in data:
        dept_id = (data["department_id"] or "").strip() or None
        if dept_id:
            if not ObjectId.is_valid(dept_id) or not db["departments"].find_one({
                "_id": ObjectId(dept_id),
                "organization_id": org_id,
            }):
                raise ValueError("Phòng ban không thuộc công ty này.")
        updates["department_id"] = dept_id

    if "position_id" in data:
        pos_id = (data["position_id"] or "").strip() or None
        if pos_id:
            if not ObjectId.is_valid(pos_id) or not db["positions"].find_one({
                "_id": ObjectId(pos_id),
                "organization_id": org_id,
            }):
                raise ValueError("Chức vụ không thuộc công ty này.")
        updates["position_id"] = pos_id

    if "manager_user_id" in data:
        mgr_id = (data["manager_user_id"] or "").strip() or None
        if mgr_id and not db["memberships"].find_one({
            "organization_id": org_id,
            "user_id": mgr_id,
            "status": "active",
        }):
            raise ValueError("Người quản lý trực tiếp phải là thành viên active trong công ty.")
        updates["manager_user_id"] = mgr_id

    if "team_member_ids" in data and isinstance(data["team_member_ids"], list):
        updates["team_member_ids"] = [str(uid).strip() for uid in data["team_member_ids"] if str(uid).strip()]

    if "scope_department_ids" in data and isinstance(data["scope_department_ids"], list):
        valid_scopes = []
        for did in data["scope_department_ids"]:
            s_id = str(did).strip()
            if ObjectId.is_valid(s_id) and db["departments"].find_one({
                "_id": ObjectId(s_id),
                "organization_id": org_id,
            }):
                valid_scopes.append(s_id)
        updates["scope_department_ids"] = valid_scopes

    if "employment_type" in data and data["employment_type"] in {
        "full_time",
        "part_time",
        "intern",
        "contract",
    }:
        updates["employment_type"] = data["employment_type"]

    if "work_status" in data and data["work_status"] in {
        "working",
        "on_leave",
        "suspended",
        "resigned",
    }:
        updates["work_status"] = data["work_status"]
        # Đồng bộ khóa/mở khóa membership nếu đổi trạng thái làm việc sang suspended/working
        if data["work_status"] == "suspended" and mem.get("role") != "owner":
            db["memberships"].update_one(
                {"_id": mem["_id"]},
                {"$set": {"status": "suspended", "updated_at": utc_now()}},
            )
            mem = db["memberships"].find_one({"_id": mem["_id"]})
        elif data["work_status"] == "working" and mem.get("status") == "suspended":
            db["memberships"].update_one(
                {"_id": mem["_id"]},
                {"$set": {"status": "active", "updated_at": utc_now()}},
            )
            mem = db["memberships"].find_one({"_id": mem["_id"]})

    if "hire_date" in data:
        updates["hire_date"] = (str(data["hire_date"]).strip() or None) if data["hire_date"] is not None else None

    if "notes" in data and data["notes"] is not None:
        updates["notes"] = str(data["notes"]).strip()[:500]

    now = utc_now()
    db["employee_profiles"].update_one(
        {"organization_id": org_id, "user_id": str(target_user_id)},
        {
            "$set": {**updates, "updated_by": str(actor_id), "updated_at": now},
            "$setOnInsert": {
                "organization_id": org_id,
                "user_id": str(target_user_id),
                "created_at": now,
            },
        },
        upsert=True,
    )

    action = "employee_profile_updated"
    if before_snapshot.get("department_id") != updates.get("department_id"):
        action = "employee_department_assigned"
    elif before_snapshot.get("position_id") != updates.get("position_id"):
        action = "employee_position_assigned"
    elif before_snapshot.get("work_status") != updates.get("work_status"):
        action = "employee_status_changed"
    elif (
        before_snapshot.get("scope_department_ids") != updates.get("scope_department_ids")
        or before_snapshot.get("team_member_ids") != updates.get("team_member_ids")
    ):
        action = "employee_scope_updated"

    record_permission_audit(
        db,
        organization_id=org_id,
        target_user_id=str(target_user_id),
        target_role=mem.get("role"),
        action=action,
        before=before_snapshot,
        after=updates,
        actor_id=actor_id,
    )

    return get_employee_detail(
        db,
        org_id=org_id,
        actor_user_id=actor_id,
        actor_role="owner",
        target_user_id=str(target_user_id),
    )


def get_org_rbac_matrix(db, org_id: ObjectId, current_role: str) -> dict:
    roles_payload = []
    for role_key in sorted(ROLE_HIERARCHY.keys(), key=lambda r: -ROLE_HIERARCHY[r]):
        roles_payload.append({
            "role": role_key,
            "role_label": ROLE_LABELS[role_key],
            "level": ROLE_HIERARCHY[role_key],
            "permissions": get_effective_permissions(db, org_id, role_key),
            "default_permissions": DEFAULT_ROLE_PERMISSIONS[role_key],
        })

    return {
        "current_role": current_role,
        "current_role_label": ROLE_LABELS.get(current_role, current_role),
        "current_permissions": get_effective_permissions(db, org_id, current_role),
        "all_permissions": ALL_PERMISSIONS,
        "roles": roles_payload,
    }


def update_role_permissions(
    db,
    *,
    org_id: ObjectId,
    actor_role: str,
    actor_id: str,
    target_role: str,
    permissions: list[str],
) -> dict:
    ensure_employee_permission_indexes(db)
    if target_role not in ROLE_HIERARCHY:
        raise ValueError("Vai trò không hợp lệ.")
    if target_role == "owner":
        raise ValueError("Không thể chỉnh sửa bộ quyền mặc định của Owner.")
    if actor_role != "owner" and ROLE_HIERARCHY.get(target_role, 0) >= ROLE_HIERARCHY.get("company_admin", 50):
        raise PermissionError("Bạn không có quyền chỉnh sửa quyền hạn của vai trò này.")

    if not isinstance(permissions, list):
        raise ValueError("Danh sách permissions phải là mảng.")

    clean_perms = []
    for p in permissions:
        if p not in ALL_PERMISSIONS:
            raise ValueError(f"Quyền hạn không hợp lệ: {p}")
        if p not in clean_perms:
            clean_perms.append(p)

    before_perms = get_effective_permissions(db, org_id, target_role)
    now = utc_now()
    db["org_role_permissions"].update_one(
        {"organization_id": org_id, "role": target_role},
        {
            "$set": {
                "permissions": clean_perms,
                "updated_by": str(actor_id),
                "updated_at": now,
            },
            "$setOnInsert": {
                "organization_id": org_id,
                "role": target_role,
            },
        },
        upsert=True,
    )

    record_permission_audit(
        db,
        organization_id=org_id,
        target_user_id="",
        target_role=target_role,
        action="role_permissions_updated",
        before={"permissions": before_perms},
        after={"permissions": clean_perms},
        actor_id=actor_id,
    )

    return {
        "role": target_role,
        "role_label": ROLE_LABELS[target_role],
        "permissions": clean_perms,
    }