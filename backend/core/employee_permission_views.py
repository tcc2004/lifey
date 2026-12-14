# core/employee_permission_views.py
from pymongo import DESCENDING
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.mongo import get_mongo_database
from core.permissions.jwt_auth import jwt_required
from core.permissions.rbac import require_org_permission
from core.services.employee_permission_service import (
    create_department,
    create_position,
    get_employee_detail,
    get_org_rbac_matrix,
    list_scoped_employees,
    serialize_department,
    serialize_position,
    update_department,
    update_employee_profile,
    update_position,
    update_role_permissions,
)


def _handle_exc(exc: Exception):
    if isinstance(exc, PermissionError):
        return Response({"success": False, "message": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, LookupError):
        return Response({"success": False, "message": str(exc)}, status=status.HTTP_404_NOT_FOUND)
    return Response({"success": False, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET", "POST"])
@jwt_required
@require_org_permission("departments.view")
def org_departments(request, organization_id):
    db = get_mongo_database()
    if request.method == "GET":
        items = list(db["departments"].find({"organization_id": request.org_id}).sort("name", 1))
        return Response({"success": True, "departments": [serialize_department(d) for d in items]})

    if "departments.manage" not in request.effective_permissions:
        return Response({"success": False, "message": "Bạn không có quyền tạo phòng ban."}, status=403)
    try:
        created = create_department(db, request.org_id, str(request.current_user["_id"]), request.data)
        return Response({"success": True, "message": "Tạo phòng ban thành công.", "department": created}, status=201)
    except (ValueError, PermissionError, LookupError) as exc:
        return _handle_exc(exc)


@api_view(["PATCH"])
@jwt_required
@require_org_permission("departments.manage")
def org_department_detail(request, organization_id, department_id):
    db = get_mongo_database()
    try:
        updated = update_department(db, request.org_id, department_id, str(request.current_user["_id"]), request.data)
        return Response({"success": True, "message": "Cập nhật phòng ban thành công.", "department": updated})
    except (ValueError, PermissionError, LookupError) as exc:
        return _handle_exc(exc)


@api_view(["GET", "POST"])
@jwt_required
@require_org_permission("positions.view")
def org_positions(request, organization_id):
    db = get_mongo_database()
    if request.method == "GET":
        items = list(db["positions"].find({"organization_id": request.org_id}).sort("name", 1))
        return Response({"success": True, "positions": [serialize_position(p) for p in items]})

    if "positions.manage" not in request.effective_permissions:
        return Response({"success": False, "message": "Bạn không có quyền tạo chức vụ."}, status=403)
    try:
        created = create_position(db, request.org_id, str(request.current_user["_id"]), request.data)
        return Response({"success": True, "message": "Tạo chức vụ thành công.", "position": created}, status=201)
    except (ValueError, PermissionError, LookupError) as exc:
        return _handle_exc(exc)


@api_view(["PATCH"])
@jwt_required
@require_org_permission("positions.manage")
def org_position_detail(request, organization_id, position_id):
    db = get_mongo_database()
    try:
        updated = update_position(db, request.org_id, position_id, str(request.current_user["_id"]), request.data)
        return Response({"success": True, "message": "Cập nhật chức vụ thành công.", "position": updated})
    except (ValueError, PermissionError, LookupError) as exc:
        return _handle_exc(exc)


@api_view(["GET"])
@jwt_required
@require_org_permission("employees.view")
def org_employees_list(request, organization_id):
    db = get_mongo_database()
    filters = {
        "department_id": (request.query_params.get("department_id") or "").strip(),
        "position_id": (request.query_params.get("position_id") or "").strip(),
        "role": (request.query_params.get("role") or "").strip(),
        "work_status": (request.query_params.get("work_status") or "").strip(),
        "q": (request.query_params.get("q") or "").strip(),
    }
    employees = list_scoped_employees(
        db,
        org_id=request.org_id,
        actor_user_id=str(request.current_user["_id"]),
        actor_role=request.membership.get("role", "employee"),
        filters=filters,
    )
    return Response({"success": True, "employees": employees})


@api_view(["GET", "PATCH"])
@jwt_required
@require_org_permission("employees.view")
def org_employee_detail(request, organization_id, user_id):
    db = get_mongo_database()
    actor_id = str(request.current_user["_id"])
    actor_role = request.membership.get("role", "employee")

    if request.method == "GET":
        try:
            emp = get_employee_detail(
                db,
                org_id=request.org_id,
                actor_user_id=actor_id,
                actor_role=actor_role,
                target_user_id=user_id,
            )
            return Response({"success": True, "employee": emp})
        except (ValueError, PermissionError, LookupError) as exc:
            return _handle_exc(exc)

    if "employees.manage" not in request.effective_permissions:
        return Response({"success": False, "message": "Bạn không có quyền cập nhật hồ sơ nhân viên."}, status=403)
    try:
        updated = update_employee_profile(
            db,
            org_id=request.org_id,
            actor_id=actor_id,
            target_user_id=user_id,
            data=request.data,
        )
        return Response({"success": True, "message": "Cập nhật hồ sơ nhân viên thành công.", "employee": updated})
    except (ValueError, PermissionError, LookupError) as exc:
        return _handle_exc(exc)


@api_view(["GET", "PUT"])
@jwt_required
@require_org_permission("roles.view")
def org_rbac_matrix(request, organization_id):
    db = get_mongo_database()
    actor_role = request.membership.get("role", "employee")
    if request.method == "GET":
        return Response({"success": True, **get_org_rbac_matrix(db, request.org_id, actor_role)})

    if "roles.manage" not in request.effective_permissions:
        return Response({"success": False, "message": "Bạn không có quyền cấu hình phân quyền."}, status=403)

    target_role = (request.data.get("role") or "").strip()
    permissions = request.data.get("permissions")
    try:
        updated = update_role_permissions(
            db,
            org_id=request.org_id,
            actor_role=actor_role,
            actor_id=str(request.current_user["_id"]),
            target_role=target_role,
            permissions=permissions,
        )
        return Response({"success": True, "message": "Cập nhật quyền hạn vai trò thành công.", "role_policy": updated})
    except (ValueError, PermissionError, LookupError) as exc:
        return _handle_exc(exc)


@api_view(["GET"])
@jwt_required
@require_org_permission("audits.view")
def org_permission_audits(request, organization_id):
    db = get_mongo_database()
    logs = list(
        db["permission_audit_logs"]
        .find({"organization_id": request.org_id})
        .sort("created_at", DESCENDING)
        .limit(100)
    )
    serialized = [
        {
            "id": str(item["_id"]),
            "organization_id": str(item["organization_id"]),
            "target_user_id": item.get("target_user_id", ""),
            "target_role": item.get("target_role"),
            "action": item.get("action", ""),
            "before": item.get("before") or {},
            "after": item.get("after") or {},
            "actor_id": item.get("actor_id", ""),
            "created_at": item["created_at"].isoformat() if item.get("created_at") else None,
        }
        for item in logs
    ]
    return Response({"success": True, "audits": serialized})