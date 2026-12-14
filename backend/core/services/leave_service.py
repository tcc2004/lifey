from datetime import datetime, timedelta, timezone
from bson import ObjectId
from pymongo import ASCENDING, DESCENDING


def utc_now():
    return datetime.now(timezone.utc)


def ensure_leave_indexes(db):
    db["leave_types"].create_index([("organization_id", ASCENDING), ("code", ASCENDING)], unique=True)
    db["leave_requests"].create_index([("organization_id", ASCENDING), ("user_id", ASCENDING), ("date_from", ASCENDING)])
    db["leave_balances"].create_index([("organization_id", ASCENDING), ("user_id", ASCENDING), ("year", ASCENDING)], unique=False)


def serialize_leave_request(doc):
    return {
        "id": str(doc["_id"]),
        "organization_id": str(doc["organization_id"]),
        "user_id": str(doc["user_id"]),
        "leave_type_id": str(doc["leave_type_id"]),
        "date_from": doc["date_from"],
        "date_to": doc["date_to"],
        "reason": doc.get("reason", ""),
        "attachment_url": doc.get("attachment_url"),
        "status": doc.get("status", "pending"),
        "reviewed_by": str(doc["reviewed_by"]) if doc.get("reviewed_by") else None,
        "review_note": doc.get("review_note", ""),
        "created_at": doc["created_at"].isoformat() if doc.get("created_at") else None,
    }


def get_leave_balance(db, org_id, user_id, year):
    balance = db["leave_balances"].find_one({"organization_id": org_id, "user_id": str(user_id), "year": int(year)})
    if balance:
        return balance
    return {"organization_id": org_id, "user_id": str(user_id), "year": int(year),
            "annual_days": 12, "used_days": 0, "remaining_days": 12}


def create_leave_request(db, org, membership, data):
    ensure_leave_indexes(db)
    leave_type_id = (data.get("leave_type_id") or "").strip()
    date_from = (data.get("date_from") or "").strip()
    date_to = (data.get("date_to") or "").strip()
    reason = (data.get("reason") or "").strip()
    if not leave_type_id or not date_from or not date_to:
        raise ValueError("Loại phép, ngày bắt đầu và ngày kết thúc là bắt buộc.")
    if not ObjectId.is_valid(leave_type_id):
        raise ValueError("Leave type ID không hợp lệ.")
    start = datetime.strptime(date_from, "%Y-%m-%d").date()
    end = datetime.strptime(date_to, "%Y-%m-%d").date()
    if end < start:
        raise ValueError("Ngày kết thúc không được nhỏ hơn ngày bắt đầu.")
    leave_type = db["leave_types"].find_one({"_id": ObjectId(leave_type_id), "organization_id": org["_id"], "status": "active"})
    if not leave_type:
        raise LookupError("Không tìm thấy loại phép đang hoạt động.")
    if db["leave_requests"].find_one({
        "organization_id": org["_id"],
        "user_id": str(membership["user_id"]),
        "status": {"$in": ["pending", "approved"]},
        "$or": [{"date_from": {"$lte": date_to}, "date_to": {"$gte": date_from}}],
    }):
        raise ValueError("Đơn nghỉ phép bị trùng ngày với đơn hiện có.")
    days = (end - start).days + 1
    year = start.year
    balance = get_leave_balance(db, org["_id"], membership["user_id"], year)
    remaining = int(balance.get("remaining_days", 12))
    if not leave_type.get("is_unlimited", False) and days > remaining:
        raise ValueError("Số ngày phép còn lại không đủ.")
    doc = {
        "organization_id": org["_id"],
        "user_id": str(membership["user_id"]),
        "leave_type_id": ObjectId(leave_type_id),
        "date_from": date_from,
        "date_to": date_to,
        "reason": reason,
        "attachment_url": (data.get("attachment_url") or "").strip() or None,
        "status": "pending",
        "created_at": utc_now(),
        "updated_at": utc_now(),
        "audit_trail": [{"action": "leave_requested", "actor_id": str(membership["user_id"]), "at": utc_now().isoformat()}],
    }
    res = db["leave_requests"].insert_one(doc)
    doc["_id"] = res.inserted_id
    return serialize_leave_request(doc)


def review_leave_request(db, org_id, actor_id, actor_role, request_id, approve, review_note):
    if not ObjectId.is_valid(request_id):
        raise ValueError("Leave request ID không hợp lệ.")
    oid = ObjectId(request_id)
    existing = db["leave_requests"].find_one({"_id": oid, "organization_id": org_id})
    if not existing:
        raise LookupError("Không tìm thấy đơn nghỉ phép.")
    if existing["status"] != "pending":
        raise ValueError("Đơn nghỉ phép đã được xử lý.")
    if existing["user_id"] == str(actor_id):
        raise PermissionError("Không thể tự phê duyệt đơn nghỉ phép của chính mình.")
    updates = {
        "status": "approved" if approve else "rejected",
        "reviewed_by": str(actor_id),
        "review_note": (review_note or "").strip(),
        "updated_at": utc_now(),
    }
    if approve:
        start = datetime.strptime(existing["date_from"], "%Y-%m-%d").date()
        end = datetime.strptime(existing["date_to"], "%Y-%m-%d").date()
        used_days = (end - start).days + 1
        year = start.year
        balance = get_leave_balance(db, org_id, existing["user_id"], year)
        used = int(balance.get("used_days", 0)) + used_days
        remaining = max(0, int(balance.get("annual_days", 12)) - used)
        db["leave_balances"].update_one(
            {"organization_id": org_id, "user_id": existing["user_id"], "year": year},
            {"$set": {"organization_id": org_id, "user_id": existing["user_id"], "year": year,
                      "annual_days": int(balance.get("annual_days", 12)), "used_days": used,
                      "remaining_days": remaining, "updated_at": utc_now()}},
            upsert=True,
        )
    db["leave_requests"].update_one({"_id": oid}, {"$set": updates})
    return serialize_leave_request(db["leave_requests"].find_one({"_id": oid}))
