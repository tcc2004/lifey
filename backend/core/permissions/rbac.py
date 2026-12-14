from functools import wraps
from bson import ObjectId
from rest_framework import status
from rest_framework.response import Response

from core.mongo import get_mongo_database

ROLE_HIERARCHY = {
    "owner": 60,
    "company_admin": 50,
    "l1_director": 40,
    "l2_manager": 30,
    "l3_leader": 20,
    "employee": 10,
}

ROLE_LABELS = {
    "owner": "Owner",
    "company_admin": "Company Admin",
    "l1_director": "L1 – Director",
    "l2_manager": "L2 – Manager",
    "l3_leader": "L3 – Leader",
    "employee": "Employee",
}

ALL_PERMISSIONS = [
    "workspace.view",
    "workspace.update",
    "members.view",
    "members.invite",
    "members.role.change",
    "members.status.manage",
    "ownership.transfer",
    "history.view",
    "employees.view",
    "employees.manage",
    "departments.view",
    "departments.manage",
    "positions.view",
    "positions.manage",
    "roles.view",
    "roles.manage",
    "audits.view",
    "attendance.self",
    "attendance.view_team",
    "attendance.view_dept",
    "attendance.view_org",
    "attendance.manage",
]

DEFAULT_ROLE_PERMISSIONS = {
    "owner": list(ALL_PERMISSIONS),
    "company_admin": [
        "workspace.view",
        "workspace.update",
        "members.view",
        "members.invite",
        "members.role.change",
        "members.status.manage",
        "history.view",
        "employees.view",
        "employees.manage",
        "departments.view",
        "departments.manage",
        "positions.view",
        "positions.manage",
        "roles.view",
        "roles.manage",
        "audits.view",
        "attendance.view_org",
        "attendance.manage",
    ],
    "l1_director": [
        "workspace.view",
        "members.view",
        "history.view",
        "employees.view",
        "departments.view",
        "positions.view",
        "roles.view",
        "audits.view",
        "attendance.view_org",
    ],
    "l2_manager": [
        "workspace.view",
        "members.view",
        "history.view",
        "employees.view",
        "departments.view",
        "positions.view",
        "attendance.view_dept",
    ],
    "l3_leader": [
        "workspace.view",
        "members.view",
        "employees.view",
        "departments.view",
        "positions.view",
        "attendance.view_team",
    ],
    "employee": [
        "workspace.view",
        "employees.view",
        "departments.view",
        "positions.view",
        "attendance.self",
    ],
}

ROLE_PERMISSIONS = DEFAULT_ROLE_PERMISSIONS


def get_effective_permissions(db, organization_id: ObjectId, role: str | None) -> list[str]:
    if not role:
        return []
    base = list(DEFAULT_ROLE_PERMISSIONS.get(role, []))
    if role == "owner":
        return base
    override = db["org_role_permissions"].find_one({
        "organization_id": organization_id,
        "role": role,
    })
    if override and isinstance(override.get("permissions"), list):
        valid = [p for p in override["permissions"] if p in ALL_PERMISSIONS]
        return valid
    return base


def has_permission(
    role: str | None,
    permission: str,
    db=None,
    organization_id: ObjectId | None = None,
) -> bool:
    if not role:
        return False
    if db is not None and organization_id is not None:
        return permission in get_effective_permissions(db, organization_id, role)
    return permission in DEFAULT_ROLE_PERMISSIONS.get(role, [])


def get_org_and_active_membership(db, organization_id: str, user_id: str):
    if not ObjectId.is_valid(organization_id):
        raise ValueError("Organization ID không hợp lệ.")

    org_id = ObjectId(organization_id)
    org = db["organizations"].find_one({"_id": org_id, "status": "active"})
    if not org:
        raise LookupError("Không tìm thấy tổ chức hoặc tổ chức đã ngừng hoạt động.")

    membership = db["memberships"].find_one({
        "organization_id": org_id,
        "user_id": str(user_id),
        "status": "active",
    })
    if not membership:
        raise PermissionError(
            "Bạn không phải là thành viên đang hoạt động của tổ chức này."
        )

    return org, membership


def can_user_access_employee_record(
    db,
    *,
    org_id: ObjectId,
    actor_user_id: str,
    actor_role: str,
    target_user_id: str,
    target_profile: dict | None,
) -> bool:
    """
    Kiểm soát phạm vi dữ liệu (Data Scope) theo cấp bậc trong cùng một công ty:
    - Owner / Company Admin: toàn bộ nhân viên trong công ty.
    - L1 Director: toàn công ty hoặc các phòng ban được gán trong scope_department_ids.
    - L2 Manager: nhân viên thuộc phòng ban mình quản lý hoặc nằm trong scope_department_ids.
    - L3 Leader: chính mình, nhân viên do mình làm manager_user_id, hoặc nằm trong team_member_ids.
    - Employee: chỉ hồ sơ của chính mình.
    """
    if str(actor_user_id) == str(target_user_id):
        return True
    if actor_role in {"owner", "company_admin"}:
        return True

    actor_profile = db["employee_profiles"].find_one({
        "organization_id": org_id,
        "user_id": str(actor_user_id),
    }) or {}

    target_dept = (target_profile or {}).get("department_id")

    if actor_role == "l1_director":
        scoped_depts = actor_profile.get("scope_department_ids") or []
        if not scoped_depts:
            return True
        return bool(target_dept and str(target_dept) in [str(d) for d in scoped_depts])

    if actor_role == "l2_manager":
        managed_depts = set(str(d) for d in (actor_profile.get("scope_department_ids") or []))
        if actor_profile.get("department_id"):
            managed_depts.add(str(actor_profile["department_id"]))
        for dept in db["departments"].find({"organization_id": org_id, "manager_user_id": str(actor_user_id)}):
            managed_depts.add(str(dept["_id"]))
        return bool(target_dept and str(target_dept) in managed_depts)

    if actor_role == "l3_leader":
        team_ids = set(str(uid) for uid in (actor_profile.get("team_member_ids") or []))
        if str(target_user_id) in team_ids:
            return True
        if (target_profile or {}).get("manager_user_id") == str(actor_user_id):
            return True
        return False

    return False


def require_org_permission(permission: str):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, organization_id, *args, **kwargs):
            db = get_mongo_database()
            user_id = str(request.current_user["_id"])
            try:
                org, membership = get_org_and_active_membership(
                    db, organization_id, user_id
                )
            except ValueError as exc:
                return Response(
                    {"success": False, "message": str(exc)},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            except LookupError as exc:
                return Response(
                    {"success": False, "message": str(exc)},
                    status=status.HTTP_404_NOT_FOUND,
                )
            except PermissionError as exc:
                return Response(
                    {"success": False, "message": str(exc)},
                    status=status.HTTP_403_FORBIDDEN,
                )

            role = membership.get("role")
            effective_perms = get_effective_permissions(db, org["_id"], role)
            if permission not in effective_perms:
                return Response(
                    {
                        "success": False,
                        "message": "Bạn không có quyền thực hiện thao tác này.",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            request.org = org
            request.org_id = org["_id"]
            request.membership = membership
            request.effective_permissions = effective_perms
            return view_func(request, organization_id, *args, **kwargs)

        return wrapper

    return decorator