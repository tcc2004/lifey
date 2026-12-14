# core/attendance_views.py
from datetime import datetime
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from pymongo import ASCENDING, DESCENDING

from core.mongo import get_mongo_database
from core.permissions.jwt_auth import jwt_required
from core.permissions.rbac import get_org_and_active_membership
from core.services.attendance_service import (
    assign_shift,
    build_timesheet,
    build_attendance_statistics,
    create_holiday,
    create_correction_request,
    create_schedule,
    create_shift_swap,
    ensure_default_schedule,
    export_attendance_excel,
    list_attendance_records,
    list_corrections,
    perform_check_in,
    perform_check_out,
    review_correction_request,
    review_shift_swap,
    serialize_holiday,
    serialize_schedule,
    serialize_shift_swap,
    set_timesheet_lock,
    update_holiday,
    update_schedule,
)

ATTENDANCE_MANAGER_ROLES = {"owner", "company_admin", "l1_director", "l2_manager", "l3_leader"}
SCHEDULE_ADMIN_ROLES = {"owner", "company_admin"}


def _resolve_context(request, organization_id: str):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])
    org, membership = get_org_and_active_membership(db, organization_id, user_id)
    return db, org, membership


def _err(exc: Exception):
    if isinstance(exc, PermissionError):
        return Response({"success": False, "message": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, LookupError):
        return Response({"success": False, "message": str(exc)}, status=status.HTTP_404_NOT_FOUND)
    return Response({"success": False, "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET", "POST"])
@jwt_required
def attendance_schedules(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)

    if request.method == "GET":
        ensure_default_schedule(db, org)
        items = list(db["work_schedules"].find({"organization_id": org["_id"]}).sort("created_at", 1))
        return Response({"success": True, "schedules": [serialize_schedule(s) for s in items]})

    if membership.get("role") not in SCHEDULE_ADMIN_ROLES:
        return Response({"success": False, "message": "Chỉ Owner hoặc Company Admin mới được tạo ca làm việc."}, status=403)
    try:
        created = create_schedule(db, org, request.data)
        return Response({"success": True, "message": "Tạo ca làm việc thành công.", "schedule": created}, status=201)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["PATCH"])
@jwt_required
def attendance_schedule_detail(request, organization_id, schedule_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)

    if membership.get("role") not in SCHEDULE_ADMIN_ROLES:
        return Response({"success": False, "message": "Chỉ Owner hoặc Company Admin mới được cập nhật ca làm việc."}, status=403)
    try:
        updated = update_schedule(db, org["_id"], schedule_id, request.data)
        return Response({"success": True, "message": "Cập nhật ca làm việc thành công.", "schedule": updated})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET", "POST"])
@jwt_required
def attendance_holidays(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)

    if request.method == "GET":
        items = list(db["company_holidays"].find({
            "organization_id": org["_id"],
            "status": "active",
        }).sort("date", ASCENDING))
        from core.services.attendance_service import serialize_holiday
        return Response({"success": True, "holidays": [serialize_holiday(item) for item in items]})

    if membership.get("role") not in SCHEDULE_ADMIN_ROLES:
        return Response({"success": False, "message": "Chỉ Owner hoặc Company Admin mới được quản lý ngày nghỉ."}, status=403)
    try:
        created = create_holiday(db, org, str(membership["user_id"]), request.data)
        return Response({"success": True, "message": "Đã thêm ngày nghỉ.", "holiday": created}, status=201)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["PATCH"])
@jwt_required
def attendance_holiday_detail(request, organization_id, holiday_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)
    if membership.get("role") not in SCHEDULE_ADMIN_ROLES:
        return Response({"success": False, "message": "Chỉ Owner hoặc Company Admin mới được quản lý ngày nghỉ."}, status=403)
    try:
        updated = update_holiday(db, org["_id"], holiday_id, request.data)
        return Response({"success": True, "message": "Đã cập nhật ngày nghỉ.", "holiday": updated})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET", "POST"])
@jwt_required
def attendance_shift_swaps(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)

    if request.method == "GET":
        query = {"organization_id": org["_id"]}
        if membership.get("role") == "employee":
            uid = str(membership["user_id"])
            query["$or"] = [{"requester_user_id": uid}, {"target_user_id": uid}]
        items = list(db["shift_swap_requests"].find(query).sort("created_at", DESCENDING).limit(200))
        from core.services.attendance_service import serialize_shift_swap
        return Response({"success": True, "swaps": [serialize_shift_swap(item) for item in items]})

    try:
        created = create_shift_swap(db, org, membership, request.data)
        return Response({"success": True, "message": "Đã gửi yêu cầu đổi ca.", "swap": created}, status=201)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["POST"])
@jwt_required
def attendance_shift_swap_review(request, organization_id, swap_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)
    if membership.get("role") not in SCHEDULE_ADMIN_ROLES:
        return Response({"success": False, "message": "Chỉ Owner hoặc Company Admin mới được duyệt đổi ca."}, status=403)
    decision = (request.data.get("decision") or "").strip().lower()
    if decision not in {"approve", "reject"}:
        return Response({"success": False, "message": "Quyết định phải là approve hoặc reject."}, status=400)
    try:
        updated = review_shift_swap(
            db, org["_id"], str(membership["user_id"]), swap_id,
            approve=(decision == "approve"),
            review_note=request.data.get("review_note") or "",
        )
        return Response({"success": True, "message": "Đã xử lý yêu cầu đổi ca.", "swap": updated})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET", "POST"])
@jwt_required
def attendance_assignments(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)

    role = membership.get("role", "employee")
    user_id = str(membership["user_id"])

    if request.method == "GET":
        query = {"organization_id": org["_id"]}
        if role == "employee":
            query["user_id"] = user_id
        items = list(db["shift_assignments"].find(query).sort("effective_from", -1).limit(100))
        schedules = {str(s["_id"]): s for s in db["work_schedules"].find({"organization_id": org["_id"]})}
        members = {str(m["user_id"]): m for m in db["memberships"].find({"organization_id": org["_id"]})}
        serialized = [
            {
                "id": str(a["_id"]),
                "user_id": str(a["user_id"]),
                "user_full_name": (members.get(str(a["user_id"])) or {}).get("user_full_name", ""),
                "schedule_id": str(a["schedule_id"]),
                "schedule_name": (schedules.get(str(a["schedule_id"])) or {}).get("name", ""),
                "effective_from": a.get("effective_from"),
                "effective_to": a.get("effective_to"),
            }
            for a in items
        ]
        return Response({"success": True, "assignments": serialized})

    if role not in SCHEDULE_ADMIN_ROLES:
        return Response({"success": False, "message": "Chỉ Owner hoặc Company Admin mới được phân ca."}, status=403)
    try:
        created = assign_shift(db, org_id=org["_id"], actor_id=user_id, data=request.data)
        return Response({"success": True, "message": "Phân ca làm việc thành công.", "assignment": created}, status=201)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["POST"])
@jwt_required
def attendance_check_in(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
        record = perform_check_in(
            db,
            org=org,
            membership=membership,
            client_request_id=(request.data.get("client_request_id") or "").strip() or None,
            note=request.data.get("note") or "",
        )
        return Response({"success": True, "message": "Check-in thành công.", "record": record})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["POST"])
@jwt_required
def attendance_check_out(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
        record = perform_check_out(
            db,
            org=org,
            membership=membership,
            client_request_id=(request.data.get("client_request_id") or "").strip() or None,
            note=request.data.get("note") or "",
        )
        return Response({"success": True, "message": "Check-out thành công.", "record": record})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET"])
@jwt_required
def attendance_records_list(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
        filters = {
            "user_id": request.query_params.get("user_id", ""),
            "month": request.query_params.get("month", ""),
            "date_from": request.query_params.get("date_from", ""),
            "date_to": request.query_params.get("date_to", ""),
            "status": request.query_params.get("status", ""),
        }
        records = list_attendance_records(
            db,
            org=org,
            actor_user_id=str(membership["user_id"]),
            actor_role=membership.get("role", "employee"),
            filters=filters,
        )
        stats = build_attendance_statistics(records)
        return Response({"success": True, "records": records, "statistics": stats})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET"])
@jwt_required
def attendance_calendar(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
        month = (request.query_params.get("month") or datetime.utcnow().strftime("%Y-%m")).strip()
        department_id = (request.query_params.get("department_id") or "").strip()
        target_user_id = (request.query_params.get("user_id") or ("" if department_id else str(membership["user_id"]))).strip()
        records = list_attendance_records(
            db,
            org=org,
            actor_user_id=str(membership["user_id"]),
            actor_role=membership.get("role", "employee"),
            filters={"month": month, "user_id": target_user_id},
        )
        by_date = {r["work_date"]: r for r in records}
        assignment_query = {"organization_id": org["_id"]}
        if target_user_id:
            assignment_query["user_id"] = target_user_id
        elif department_id:
            department_profiles = db["employee_profiles"].find({
                "organization_id": org["_id"],
                "department_id": department_id,
            })
            department_user_ids = [str(profile["user_id"]) for profile in department_profiles]
            assignment_query["user_id"] = {"$in": department_user_ids}
        assignments = list(db["shift_assignments"].find(assignment_query).sort("effective_from", -1).limit(500))
        schedule_ids = {assignment["schedule_id"] for assignment in assignments}
        schedules = {str(schedule["_id"]): serialize_schedule(schedule) for schedule in db["work_schedules"].find({"_id": {"$in": list(schedule_ids)}, "organization_id": org["_id"]})}
        holiday_items = list(db["company_holidays"].find({
            "organization_id": org["_id"],
            "status": "active",
            "date": {"$regex": "^" + month + "-"},
        }).sort("date", ASCENDING))
        return Response({
            "success": True,
            "month": month,
            "user_id": target_user_id,
            "days": by_date,
            "statistics": build_attendance_statistics(records),
            "assignments": [
                {
                    "id": str(item["_id"]),
                    "user_id": str(item["user_id"]),
                    "schedule": schedules.get(str(item["schedule_id"])),
                    "effective_from": item.get("effective_from"),
                    "effective_to": item.get("effective_to"),
                }
                for item in assignments
            ],
            "holidays": [serialize_holiday(item) for item in holiday_items],
        })
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET"])
@jwt_required
def attendance_statistics(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
        month = (request.query_params.get("month") or datetime.utcnow().strftime("%Y-%m")).strip()
        records = list_attendance_records(
            db,
            org=org,
            actor_user_id=str(membership["user_id"]),
            actor_role=membership.get("role", "employee"),
            filters={"month": month, "user_id": request.query_params.get("user_id", "")},
        )
        return Response({
            "success": True,
            "month": month,
            "statistics": build_attendance_statistics(records),
        })
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET"])
@jwt_required
def attendance_timesheet(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
        month = (request.query_params.get("month") or datetime.utcnow().strftime("%Y-%m")).strip()
        target_user_id = (request.query_params.get("user_id") or "").strip()
        if membership["role"] == "employee":
            target_user_id = str(membership["user_id"])
        data = build_timesheet(db, org, month, target_user_id)
        return Response({"success": True, **data})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["POST"])
@jwt_required
def attendance_timesheet_lock(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
        if membership["role"] not in {"owner", "company_admin"}:
            return Response({"success": False, "message": "Chỉ Owner hoặc Company Admin được khóa bảng công."}, status=403)
        month = (request.data.get("month") or datetime.utcnow().strftime("%Y-%m")).strip()
        locked = bool(request.data.get("locked", True))
        data = set_timesheet_lock(db, org, str(membership["user_id"]), month, locked)
        return Response({"success": True, "message": "Đã khóa bảng công." if locked else "Đã mở khóa bảng công.", **data})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET", "POST"])
@jwt_required
def attendance_corrections(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)

    if request.method == "GET":
        items = list_corrections(
            db,
            org=org,
            actor_user_id=str(membership["user_id"]),
            actor_role=membership.get("role", "employee"),
            status_filter=(request.query_params.get("status") or "").strip(),
        )
        return Response({"success": True, "corrections": items})

    try:
        created = create_correction_request(db, org=org, membership=membership, data=request.data)
        return Response({"success": True, "message": "Đã gửi yêu cầu điều chỉnh chấm công.", "correction": created}, status=201)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["POST"])
@jwt_required
def attendance_correction_review(request, organization_id, correction_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)

    role = membership.get("role", "employee")
    if role not in ATTENDANCE_MANAGER_ROLES:
        return Response({"success": False, "message": "Bạn không có quyền phê duyệt điều chỉnh chấm công."}, status=403)

    decision = (request.data.get("decision") or "").strip().lower()
    if decision not in {"approve", "reject"}:
        return Response({"success": False, "message": "Quyết định phải là 'approve' hoặc 'reject'."}, status=400)

    try:
        updated = review_correction_request(
            db,
            org=org,
            actor_user_id=str(membership["user_id"]),
            actor_role=role,
            correction_id=correction_id,
            approve=(decision == "approve"),
            review_note=request.data.get("review_note") or "",
        )
        return Response({"success": True, "message": "Đã xử lý yêu cầu điều chỉnh chấm công.", "correction": updated})
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)


@api_view(["GET"])
@jwt_required
def attendance_export(request, organization_id):
    try:
        db, org, membership = _resolve_context(request, organization_id)
        month = (request.query_params.get("month") or datetime.utcnow().strftime("%Y-%m")).strip()
        records = list_attendance_records(
            db,
            org=org,
            actor_user_id=str(membership["user_id"]),
            actor_role=membership.get("role", "employee"),
            filters={"month": month, "user_id": request.query_params.get("user_id", "")},
        )
        stats = build_attendance_statistics(records)
        xlsx_bytes = export_attendance_excel(org, records, stats)
        resp = HttpResponse(
            xlsx_bytes,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="attendance_{org.get("slug", "company")}_{month}.xlsx"'
        return resp
    except (ValueError, LookupError, PermissionError) as exc:
        return _err(exc)