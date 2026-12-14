from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from pymongo import ASCENDING

from core.mongo import get_mongo_database
from core.permissions.jwt_auth import jwt_required
from core.permissions.rbac import get_org_and_active_membership
from core.services.leave_service import (
    create_leave_request,
    ensure_leave_indexes,
    get_leave_balance,
    review_leave_request,
    serialize_leave_request,
)


LEAVE_MANAGER_ROLES = {"owner", "company_admin", "l1_director", "l2_manager", "l3_leader"}


def _context(request, organization_id):
    db = get_mongo_database()
    uid = str(request.current_user["_id"])
    org, membership = get_org_and_active_membership(db, organization_id, uid)
    return db, org, membership


def _error(exc):
    code = status.HTTP_403_FORBIDDEN if isinstance(exc, PermissionError) else status.HTTP_404_NOT_FOUND if isinstance(exc, LookupError) else status.HTTP_400_BAD_REQUEST
    return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["GET", "POST"])
@jwt_required
def leave_types(request, organization_id):
    try:
        db, org, membership = _context(request, organization_id)
        ensure_leave_indexes(db)
    except (ValueError, LookupError, PermissionError) as exc:
        return _error(exc)
    if request.method == "GET":
        items = list(db["leave_types"].find({"organization_id": org["_id"], "status": "active"}).sort("code", ASCENDING))
        if not items:
            defaults = [
                {"organization_id": org["_id"], "code": "ANNUAL", "name": "Nghỉ phép năm", "annual_days": 12, "is_paid": True, "is_unlimited": False, "status": "active"},
                {"organization_id": org["_id"], "code": "SICK", "name": "Nghỉ ốm", "annual_days": 30, "is_paid": True, "is_unlimited": False, "status": "active"},
                {"organization_id": org["_id"], "code": "UNPAID", "name": "Nghỉ không lương", "annual_days": 0, "is_paid": False, "is_unlimited": True, "status": "active"},
            ]
            db["leave_types"].insert_many(defaults)
            items = list(db["leave_types"].find({"organization_id": org["_id"], "status": "active"}).sort("code", ASCENDING))
        return Response({"success": True, "types": [{
            "id": str(item["_id"]), "code": item["code"], "name": item["name"],
            "annual_days": int(item.get("annual_days", 12)), "is_paid": bool(item.get("is_paid", True)),
            "is_unlimited": bool(item.get("is_unlimited", False)),
        } for item in items]})
    if membership["role"] not in {"owner", "company_admin"}:
        return Response({"success": False, "message": "Chỉ Owner hoặc Company Admin được cấu hình loại phép."}, status=403)
    code = (request.data.get("code") or "").strip().upper()
    name = (request.data.get("name") or "").strip()
    if not code or not name:
        return Response({"success": False, "message": "Mã và tên loại phép là bắt buộc."}, status=400)
    doc = {
        "organization_id": org["_id"], "code": code, "name": name,
        "annual_days": max(0, int(request.data.get("annual_days", 12))),
        "is_paid": bool(request.data.get("is_paid", True)),
        "is_unlimited": bool(request.data.get("is_unlimited", False)),
        "status": "active",
    }
    try:
        result = db["leave_types"].insert_one(doc)
    except Exception:
        return Response({"success": False, "message": "Mã loại phép đã tồn tại."}, status=400)
    doc["_id"] = result.inserted_id
    return Response({"success": True, "type": {
        "id": str(doc["_id"]), "code": code, "name": name,
        "annual_days": doc["annual_days"], "is_paid": doc["is_paid"], "is_unlimited": doc["is_unlimited"],
    }}, status=201)


@api_view(["GET", "POST"])
@jwt_required
def leave_requests(request, organization_id):
    try:
        db, org, membership = _context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _error(exc)
    if request.method == "GET":
        query = {"organization_id": org["_id"]}
        if membership["role"] == "employee":
            query["user_id"] = str(membership["user_id"])
        items = list(db["leave_requests"].find(query).sort("created_at", -1).limit(200))
        year = int(request.query_params.get("year") or 2026)
        balance = get_leave_balance(db, org["_id"], membership["user_id"], year)
        return Response({"success": True, "requests": [serialize_leave_request(item) for item in items], "balance": balance})
    try:
        created = create_leave_request(db, org, membership, request.data)
        return Response({"success": True, "message": "Đã gửi đơn nghỉ phép.", "request": created}, status=201)
    except (ValueError, LookupError, PermissionError) as exc:
        return _error(exc)


@api_view(["POST"])
@jwt_required
def leave_request_review(request, organization_id, request_id):
    try:
        db, org, membership = _context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _error(exc)
    if membership["role"] not in LEAVE_MANAGER_ROLES:
        return Response({"success": False, "message": "Bạn không có quyền duyệt nghỉ phép."}, status=403)
    decision = (request.data.get("decision") or "").strip().lower()
    if decision not in {"approve", "reject"}:
        return Response({"success": False, "message": "Quyết định không hợp lệ."}, status=400)
    try:
        updated = review_leave_request(db, org["_id"], str(membership["user_id"]), membership["role"], request_id, decision == "approve", request.data.get("review_note") or "")
        return Response({"success": True, "message": "Đã xử lý đơn nghỉ phép.", "request": updated})
    except (ValueError, LookupError, PermissionError) as exc:
        return _error(exc)


@api_view(["POST"])
@jwt_required
def leave_request_cancel(request, organization_id, request_id):
    try:
        db, org, membership = _context(request, organization_id)
    except (ValueError, LookupError, PermissionError) as exc:
        return _error(exc)
    from bson import ObjectId
    if not ObjectId.is_valid(request_id):
        return Response({"success": False, "message": "Leave request ID không hợp lệ."}, status=400)
    item = db["leave_requests"].find_one({"_id": ObjectId(request_id), "organization_id": org["_id"]})
    if not item:
        return Response({"success": False, "message": "Không tìm thấy đơn nghỉ phép."}, status=404)
    if item["user_id"] != str(membership["user_id"]) and membership["role"] not in {"owner", "company_admin"}:
        return Response({"success": False, "message": "Không thể hủy đơn của người khác."}, status=403)
    if item["status"] not in {"pending"}:
        return Response({"success": False, "message": "Chỉ có thể hủy đơn đang chờ duyệt."}, status=400)
    db["leave_requests"].update_one({"_id": item["_id"]}, {"$set": {"status": "cancelled", "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc)}})
    return Response({"success": True, "message": "Đã hủy đơn nghỉ phép."})
