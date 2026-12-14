from datetime import datetime, time, timedelta, timezone
from io import BytesIO
from zoneinfo import ZoneInfo

from bson import ObjectId
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import DuplicateKeyError

from core.permissions.rbac import can_user_access_employee_record


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if getattr(dt, "tzinfo", None) is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _get_org_zone(org: dict) -> ZoneInfo:
    tz_name = (org.get("timezone") or "Asia/Ho_Chi_Minh").strip()
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return ZoneInfo("Asia/Ho_Chi_Minh")


def _format_local(dt: datetime | None, tz: ZoneInfo) -> str | None:
    aware = _ensure_utc(dt)
    if not aware:
        return None
    return aware.astimezone(tz).isoformat()


def _parse_hhmm(value: str) -> time:
    parts = (value or "").strip().split(":")
    if len(parts) != 2:
        raise ValueError("Định dạng giờ phải là HH:MM (ví dụ 08:30).")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("Giá trị giờ/phút không hợp lệ.")
    return time(hour=hour, minute=minute)


def _parse_iso_to_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    raw = str(value).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def ensure_attendance_indexes(db):
    db["work_schedules"].create_index(
        [("organization_id", ASCENDING), ("code", ASCENDING)],
        unique=True,
        name="unique_org_schedule_code",
    )
    db["shift_assignments"].create_index(
        [("organization_id", ASCENDING), ("user_id", ASCENDING), ("effective_from", DESCENDING)],
        name="org_user_shift_lookup",
    )
    db["attendance_records"].create_index(
        [("organization_id", ASCENDING), ("user_id", ASCENDING), ("work_date", ASCENDING)],
        unique=True,
        name="unique_org_user_work_date",
    )
    db["attendance_records"].create_index(
        [("organization_id", ASCENDING), ("work_date", DESCENDING)],
        name="org_work_date_desc",
    )
    db["attendance_corrections"].create_index(
        [("organization_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
        name="org_corrections_lookup",
    )
    db["company_holidays"].create_index(
        [("organization_id", ASCENDING), ("date", ASCENDING)],
        unique=True,
        name="unique_org_holiday_date",
    )
    db["shift_swap_requests"].create_index(
        [("organization_id", ASCENDING), ("status", ASCENDING), ("created_at", DESCENDING)],
        name="org_shift_swaps_lookup",
    )


def ensure_default_schedule(db, org: dict) -> dict:
    ensure_attendance_indexes(db)
    org_id = org["_id"]
    existing = db["work_schedules"].find_one({
        "organization_id": org_id,
        "status": "active",
        "is_default": True,
    })
    if existing:
        return existing

    any_active = db["work_schedules"].find_one({"organization_id": org_id, "status": "active"})
    if any_active:
        return any_active

    now = utc_now()
    doc = {
        "organization_id": org_id,
        "code": "HC-STD",
        "name": "Ca Hành Chính Chuẩn",
        "start_time": "08:30",
        "end_time": "17:30",
        "grace_late_minutes": 10,
        "early_leave_tolerance_minutes": 5,
        "break_minutes": 60,
        "working_days": [0, 1, 2, 3, 4],
        "timezone": org.get("timezone") or "Asia/Ho_Chi_Minh",
        "is_default": True,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = db["work_schedules"].insert_one(doc)
        doc["_id"] = res.inserted_id
        return doc
    except DuplicateKeyError:
        return db["work_schedules"].find_one({"organization_id": org_id, "code": "HC-STD"})


def serialize_schedule(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "organization_id": str(doc["organization_id"]),
        "code": doc.get("code", ""),
        "name": doc.get("name", ""),
        "start_time": doc.get("start_time", "08:30"),
        "end_time": doc.get("end_time", "17:30"),
        "grace_late_minutes": int(doc.get("grace_late_minutes", 0)),
        "early_leave_tolerance_minutes": int(doc.get("early_leave_tolerance_minutes", 0)),
        "break_minutes": int(doc.get("break_minutes", 60)),
        "working_days": doc.get("working_days") or [0, 1, 2, 3, 4],
        "timezone": doc.get("timezone", "Asia/Ho_Chi_Minh"),
        "is_default": bool(doc.get("is_default", False)),
        "status": doc.get("status", "active"),
    }


def create_schedule(db, org: dict, data: dict) -> dict:
    ensure_attendance_indexes(db)
    code = (data.get("code") or "").strip().upper()
    name = (data.get("name") or "").strip()
    if not code or not name:
        raise ValueError("Mã ca và tên ca làm việc là bắt buộc.")

    start_str = (data.get("start_time") or "08:30").strip()
    end_str = (data.get("end_time") or "17:30").strip()
    _parse_hhmm(start_str)
    _parse_hhmm(end_str)

    grace_late = max(0, int(data.get("grace_late_minutes", 10)))
    early_tol = max(0, int(data.get("early_leave_tolerance_minutes", 5)))
    break_mins = max(0, int(data.get("break_minutes", 60)))
    working_days = data.get("working_days")
    if not isinstance(working_days, list) or not working_days:
        working_days = [0, 1, 2, 3, 4]
    working_days = sorted({int(d) for d in working_days if 0 <= int(d) <= 6})

    is_default = bool(data.get("is_default", False))
    org_id = org["_id"]
    if is_default:
        db["work_schedules"].update_many(
            {"organization_id": org_id, "is_default": True},
            {"$set": {"is_default": False, "updated_at": utc_now()}},
        )

    now = utc_now()
    doc = {
        "organization_id": org_id,
        "code": code,
        "name": name,
        "start_time": start_str,
        "end_time": end_str,
        "grace_late_minutes": grace_late,
        "early_leave_tolerance_minutes": early_tol,
        "break_minutes": break_mins,
        "working_days": working_days,
        "timezone": org.get("timezone") or "Asia/Ho_Chi_Minh",
        "is_default": is_default,
        "status": "active",
        "created_at": now,
        "updated_at": now,
    }
    try:
        res = db["work_schedules"].insert_one(doc)
    except DuplicateKeyError:
        raise ValueError("Mã ca làm việc đã tồn tại trong công ty.")
    doc["_id"] = res.inserted_id
    return serialize_schedule(doc)


def update_schedule(db, org_id: ObjectId, schedule_id: str, data: dict) -> dict:
    if not ObjectId.is_valid(schedule_id):
        raise ValueError("Schedule ID không hợp lệ.")
    sch_oid = ObjectId(schedule_id)
    existing = db["work_schedules"].find_one({"_id": sch_oid, "organization_id": org_id})
    if not existing:
        raise LookupError("Không tìm thấy ca làm việc.")

    updates = {}
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if len(name) < 2:
            raise ValueError("Tên ca làm việc phải có ít nhất 2 ký tự.")
        updates["name"] = name
    if "start_time" in data and data["start_time"]:
        _parse_hhmm(data["start_time"])
        updates["start_time"] = data["start_time"].strip()
    if "end_time" in data and data["end_time"]:
        _parse_hhmm(data["end_time"])
        updates["end_time"] = data["end_time"].strip()
    if "grace_late_minutes" in data:
        updates["grace_late_minutes"] = max(0, int(data["grace_late_minutes"]))
    if "early_leave_tolerance_minutes" in data:
        updates["early_leave_tolerance_minutes"] = max(0, int(data["early_leave_tolerance_minutes"]))
    if "break_minutes" in data:
        updates["break_minutes"] = max(0, int(data["break_minutes"]))
    if "working_days" in data and isinstance(data["working_days"], list):
        updates["working_days"] = sorted({int(d) for d in data["working_days"] if 0 <= int(d) <= 6})
    if "status" in data and data["status"] in {"active", "inactive"}:
        updates["status"] = data["status"]
    if "is_default" in data:
        is_def = bool(data["is_default"])
        if is_def:
            db["work_schedules"].update_many(
                {"organization_id": org_id, "is_default": True},
                {"$set": {"is_default": False, "updated_at": utc_now()}},
            )
        updates["is_default"] = is_def

    if not updates:
        raise ValueError("Không có dữ liệu hợp lệ để cập nhật ca làm việc.")

    updates["updated_at"] = utc_now()
    db["work_schedules"].update_one({"_id": sch_oid}, {"$set": updates})
    return serialize_schedule(db["work_schedules"].find_one({"_id": sch_oid}))


def assign_shift(db, *, org_id: ObjectId, actor_id: str, data: dict) -> dict:
    ensure_attendance_indexes(db)
    target_user_id = (data.get("user_id") or "").strip()
    department_id = (data.get("department_id") or "").strip()
    team_user_ids = data.get("user_ids") or []
    schedule_id = (data.get("schedule_id") or "").strip()
    effective_from = (data.get("effective_from") or "").strip()
    effective_to = (data.get("effective_to") or "").strip() or None

    if not schedule_id or not effective_from:
        raise ValueError("Ca làm việc và ngày bắt đầu áp dụng là bắt buộc.")
    if not target_user_id and not department_id and not team_user_ids:
        raise ValueError("Chọn ít nhất một nhân viên hoặc một phòng ban.")

    datetime.strptime(effective_from, "%Y-%m-%d")
    if effective_to:
        datetime.strptime(effective_to, "%Y-%m-%d")
        if effective_to < effective_from:
            raise ValueError("Ngày kết thúc không được nhỏ hơn ngày bắt đầu.")

    if not ObjectId.is_valid(schedule_id):
        raise ValueError("Schedule ID không hợp lệ.")
    sch_oid = ObjectId(schedule_id)
    schedule = db["work_schedules"].find_one({
        "_id": sch_oid,
        "organization_id": org_id,
        "status": "active",
    })
    if not schedule:
        raise LookupError("Không tìm thấy ca làm việc đang hoạt động.")

    target_ids = {str(uid).strip() for uid in team_user_ids if str(uid).strip()}
    if target_user_id:
        target_ids.add(target_user_id)
    if department_id:
        if not ObjectId.is_valid(department_id):
            raise ValueError("Department ID không hợp lệ.")
        dept = db["departments"].find_one({"_id": ObjectId(department_id), "organization_id": org_id, "status": "active"})
        if not dept:
            raise LookupError("Không tìm thấy phòng ban đang hoạt động.")
        for profile in db["employee_profiles"].find({"organization_id": org_id, "department_id": department_id}):
            target_ids.add(str(profile["user_id"]))

    memberships = {}
    for mem in db["memberships"].find({
        "organization_id": org_id,
        "user_id": {"$in": list(target_ids)},
        "status": "active",
    }):
        memberships[str(mem["user_id"])] = mem
    if not memberships:
        raise LookupError("Không tìm thấy nhân viên đang hoạt động.")

    now = utc_now()
    created = []
    for uid in sorted(memberships):
        mem = memberships[uid]
        overlap = db["shift_assignments"].find_one({
            "organization_id": org_id,
            "user_id": uid,
            "effective_from": {"$lte": effective_to or "9999-12-31"},
            "$or": [
                {"effective_to": None},
                {"effective_to": {"$gte": effective_from}},
            ],
        })
        if overlap:
            raise ValueError("Nhân viên đã có ca trùng thời gian trong khoảng phân ca.")
        doc = {
            "organization_id": org_id,
            "user_id": uid,
            "schedule_id": sch_oid,
            "effective_from": effective_from,
            "effective_to": effective_to,
            "assigned_by": str(actor_id),
            "created_at": now,
            "updated_at": now,
        }
        res = db["shift_assignments"].insert_one(doc)
        created.append({
            "id": str(res.inserted_id),
            "organization_id": str(org_id),
            "user_id": uid,
            "user_full_name": mem.get("user_full_name", ""),
            "schedule_id": str(sch_oid),
            "schedule_name": schedule.get("name", ""),
            "effective_from": effective_from,
            "effective_to": effective_to,
        })
    return created[0] if len(created) == 1 else {"assignments": created, "count": len(created)}


def serialize_holiday(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "organization_id": str(doc["organization_id"]),
        "date": doc.get("date", ""),
        "name": doc.get("name", ""),
        "holiday_type": doc.get("holiday_type", "public"),
        "is_recurring": bool(doc.get("is_recurring", False)),
        "status": doc.get("status", "active"),
    }


def create_holiday(db, org: dict, actor_id: str, data: dict) -> dict:
    ensure_attendance_indexes(db)
    date_str = (data.get("date") or "").strip()
    name = (data.get("name") or "").strip()
    if not date_str or not name:
        raise ValueError("Ngày và tên ngày nghỉ là bắt buộc.")
    datetime.strptime(date_str, "%Y-%m-%d")
    holiday_type = (data.get("holiday_type") or "public").strip()
    if holiday_type not in {"public", "company", "personal_leave"}:
        raise ValueError("Loại ngày nghỉ không hợp lệ.")
    doc = {
        "organization_id": org["_id"],
        "date": date_str,
        "name": name,
        "holiday_type": holiday_type,
        "is_recurring": bool(data.get("is_recurring", False)),
        "status": "active",
        "created_by": str(actor_id),
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }
    try:
        res = db["company_holidays"].insert_one(doc)
    except DuplicateKeyError:
        raise ValueError("Ngày nghỉ này đã tồn tại.")
    doc["_id"] = res.inserted_id
    return serialize_holiday(doc)


def update_holiday(db, org_id: ObjectId, holiday_id: str, data: dict) -> dict:
    if not ObjectId.is_valid(holiday_id):
        raise ValueError("Holiday ID không hợp lệ.")
    oid = ObjectId(holiday_id)
    existing = db["company_holidays"].find_one({"_id": oid, "organization_id": org_id})
    if not existing:
        raise LookupError("Không tìm thấy ngày nghỉ.")
    updates = {}
    if data.get("name"):
        updates["name"] = str(data["name"]).strip()
    if data.get("date"):
        datetime.strptime(str(data["date"]).strip(), "%Y-%m-%d")
        updates["date"] = str(data["date"]).strip()
    if data.get("holiday_type") in {"public", "company", "personal_leave"}:
        updates["holiday_type"] = data["holiday_type"]
    if "is_recurring" in data:
        updates["is_recurring"] = bool(data["is_recurring"])
    if data.get("status") in {"active", "inactive"}:
        updates["status"] = data["status"]
    if not updates:
        raise ValueError("Không có dữ liệu hợp lệ để cập nhật.")
    updates["updated_at"] = utc_now()
    try:
        db["company_holidays"].update_one({"_id": oid}, {"$set": updates})
    except DuplicateKeyError:
        raise ValueError("Ngày nghỉ này đã tồn tại.")
    return serialize_holiday(db["company_holidays"].find_one({"_id": oid}))


def serialize_shift_swap(doc: dict) -> dict:
    return {
        "id": str(doc["_id"]),
        "organization_id": str(doc["organization_id"]),
        "requester_user_id": str(doc["requester_user_id"]),
        "target_user_id": str(doc["target_user_id"]),
        "work_date": doc.get("work_date", ""),
        "target_work_date": doc.get("target_work_date", ""),
        "reason": doc.get("reason", ""),
        "status": doc.get("status", "pending"),
        "reviewed_by": str(doc["reviewed_by"]) if doc.get("reviewed_by") else None,
        "review_note": doc.get("review_note", ""),
        "created_at": doc.get("created_at").isoformat() if doc.get("created_at") else None,
    }


def create_shift_swap(db, org: dict, membership: dict, data: dict) -> dict:
    ensure_attendance_indexes(db)
    target_user_id = (data.get("target_user_id") or "").strip()
    work_date = (data.get("work_date") or "").strip()
    target_work_date = (data.get("target_work_date") or "").strip()
    reason = (data.get("reason") or "").strip()
    if not target_user_id or not work_date or not target_work_date:
        raise ValueError("Nhân viên đổi ca, ngày đổi và ngày nhận ca là bắt buộc.")
    datetime.strptime(work_date, "%Y-%m-%d")
    datetime.strptime(target_work_date, "%Y-%m-%d")
    requester_id = str(membership["user_id"])
    if target_user_id == requester_id:
        raise ValueError("Không thể gửi yêu cầu đổi ca với chính mình.")
    mem = db["memberships"].find_one({
        "organization_id": org["_id"], "user_id": target_user_id, "status": "active"
    })
    if not mem:
        raise LookupError("Không tìm thấy nhân viên muốn đổi ca.")
    existing = db["shift_swap_requests"].find_one({
        "organization_id": org["_id"],
        "requester_user_id": requester_id,
        "target_user_id": target_user_id,
        "work_date": work_date,
        "target_work_date": target_work_date,
        "status": "pending",
    })
    if existing:
        raise ValueError("Yêu cầu đổi ca tương tự đang chờ xử lý.")
    doc = {
        "organization_id": org["_id"],
        "requester_user_id": requester_id,
        "target_user_id": target_user_id,
        "work_date": work_date,
        "target_work_date": target_work_date,
        "reason": reason,
        "status": "pending",
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }
    res = db["shift_swap_requests"].insert_one(doc)
    doc["_id"] = res.inserted_id
    return serialize_shift_swap(doc)


def review_shift_swap(db, org_id: ObjectId, actor_id: str, swap_id: str, approve: bool, review_note: str) -> dict:
    if not ObjectId.is_valid(swap_id):
        raise ValueError("Shift swap request ID không hợp lệ.")
    oid = ObjectId(swap_id)
    existing = db["shift_swap_requests"].find_one({"_id": oid, "organization_id": org_id})
    if not existing:
        raise LookupError("Không tìm thấy yêu cầu đổi ca.")
    if existing["status"] != "pending":
        raise ValueError("Yêu cầu đổi ca đã được xử lý.")
    updates = {
        "status": "approved" if approve else "rejected",
        "reviewed_by": str(actor_id),
        "review_note": (review_note or "").strip(),
        "updated_at": utc_now(),
    }
    if approve:
        requester_id = str(existing["requester_user_id"])
        target_id = str(existing["target_user_id"])
        requester_schedule = resolve_user_schedule_for_date(db, {"_id": org_id}, requester_id, existing["work_date"])
        target_schedule = resolve_user_schedule_for_date(db, {"_id": org_id}, target_id, existing["target_work_date"])
        now = utc_now()
        db["shift_assignments"].insert_many([
            {
                "organization_id": org_id, "user_id": requester_id, "schedule_id": target_schedule["_id"],
                "effective_from": existing["work_date"], "effective_to": existing["work_date"],
                "assigned_by": str(actor_id), "created_at": now, "updated_at": now,
                "source": "shift_swap", "swap_request_id": oid,
            },
            {
                "organization_id": org_id, "user_id": target_id, "schedule_id": requester_schedule["_id"],
                "effective_from": existing["target_work_date"], "effective_to": existing["target_work_date"],
                "assigned_by": str(actor_id), "created_at": now, "updated_at": now,
                "source": "shift_swap", "swap_request_id": oid,
            },
        ])
    db["shift_swap_requests"].update_one({"_id": oid}, {"$set": updates})
    return serialize_shift_swap(db["shift_swap_requests"].find_one({"_id": oid}))


def build_timesheet(db, org: dict, month: str, user_id: str = "") -> dict:
    query = {"organization_id": org["_id"], "work_date": {"$regex": "^" + month + "-"}}
    if user_id:
        query["user_id"] = str(user_id)
    records = list(db["attendance_records"].find(query).sort("work_date", ASCENDING))
    daily = []
    totals = {
        "work_days": 0,
        "worked_minutes": 0,
        "late_minutes": 0,
        "early_leave_minutes": 0,
        "overtime_minutes": 0,
    }
    for record in records:
        work_days = 1 if record.get("check_in_at") else 0
        worked = int(record.get("worked_minutes", 0))
        late = int(record.get("late_minutes", 0))
        early = int(record.get("early_leave_minutes", 0))
        overtime = int(record.get("overtime_minutes", 0))
        totals["work_days"] += work_days
        totals["worked_minutes"] += worked
        totals["late_minutes"] += late
        totals["early_leave_minutes"] += early
        totals["overtime_minutes"] += overtime
        daily.append({
            "work_date": record["work_date"],
            "user_id": str(record["user_id"]),
            "worked_minutes": worked,
            "late_minutes": late,
            "early_leave_minutes": early,
            "overtime_minutes": overtime,
            "status": record.get("status", ""),
        })
    lock = db["timesheet_locks"].find_one({"organization_id": org["_id"], "period": month})
    totals["worked_hours"] = round(totals["worked_minutes"] / 60, 2)
    totals["overtime_hours"] = round(totals["overtime_minutes"] / 60, 2)
    return {
        "month": month,
        "daily": daily,
        "totals": totals,
        "locked": bool(lock),
    }


def set_timesheet_lock(db, org: dict, actor_id: str, month: str, locked: bool) -> dict:
    datetime.strptime(month, "%Y-%m")
    oid = org["_id"]
    if locked:
        existing = db["timesheet_locks"].find_one({"organization_id": oid, "period": month})
        if existing:
            raise ValueError("Kỳ bảng công đã được khóa.")
        doc = {
            "organization_id": oid,
            "period": month,
            "locked_by": str(actor_id),
            "created_at": utc_now(),
        }
        db["timesheet_locks"].insert_one(doc)
    else:
        db["timesheet_locks"].delete_one({"organization_id": oid, "period": month})
    return {"month": month, "locked": locked}


def resolve_user_schedule_for_date(db, org: dict, user_id: str, work_date_str: str) -> dict:
    org_id = org["_id"]
    assignment = db["shift_assignments"].find_one(
        {
            "organization_id": org_id,
            "user_id": str(user_id),
            "effective_from": {"$lte": work_date_str},
            "$or": [
                {"effective_to": None},
                {"effective_to": {"$gte": work_date_str}},
            ],
        },
        sort=[("effective_from", DESCENDING), ("created_at", DESCENDING)],
    )
    if assignment:
        sch = db["work_schedules"].find_one({"_id": assignment["schedule_id"], "organization_id": org_id})
        if sch:
            return sch
    return ensure_default_schedule(db, org)


def evaluate_attendance_metrics(
    *,
    work_date_str: str,
    schedule: dict,
    tz: ZoneInfo,
    check_in_utc: datetime | None,
    check_out_utc: datetime | None,
    approved_ot_minutes: int = 0,
    is_adjusted: bool = False,
) -> dict:
    check_in_utc = _ensure_utc(check_in_utc)
    check_out_utc = _ensure_utc(check_out_utc)

    d_obj = datetime.strptime(work_date_str, "%Y-%m-%d").date()
    start_t = _parse_hhmm(schedule.get("start_time", "08:30"))
    end_t = _parse_hhmm(schedule.get("end_time", "17:30"))

    shift_start_local = datetime.combine(d_obj, start_t, tzinfo=tz)
    shift_end_local = datetime.combine(d_obj, end_t, tzinfo=tz)
    if shift_end_local <= shift_start_local:
        shift_end_local += timedelta(days=1)

    grace_late = int(schedule.get("grace_late_minutes", 10))
    early_tol = int(schedule.get("early_leave_tolerance_minutes", 5))
    break_mins = int(schedule.get("break_minutes", 60))

    late_minutes = 0
    early_leave_minutes = 0
    worked_minutes = 0
    auto_ot_minutes = 0

    if check_in_utc:
        in_local = check_in_utc.astimezone(tz)
        diff_in = int((in_local - shift_start_local).total_seconds() // 60)
        if diff_in > grace_late:
            late_minutes = diff_in

    if check_out_utc:
        out_local = check_out_utc.astimezone(tz)
        diff_early = int((shift_end_local - out_local).total_seconds() // 60)
        if diff_early > early_tol:
            early_leave_minutes = diff_early
        elif out_local > shift_end_local:
            extra = int((out_local - shift_end_local).total_seconds() // 60)
            if extra >= 30:
                auto_ot_minutes = extra

    if check_in_utc and check_out_utc and check_out_utc > check_in_utc:
        gross_mins = int((check_out_utc - check_in_utc).total_seconds() // 60)
        worked_minutes = max(0, gross_mins - (break_mins if gross_mins >= 300 else 0))

    overtime_minutes = max(int(approved_ot_minutes or 0), auto_ot_minutes)

    if not check_in_utc and not check_out_utc:
        att_status = "absent"
    elif not check_in_utc:
        att_status = "missing_checkin"
    elif not check_out_utc:
        att_status = "missing_checkout"
    elif is_adjusted:
        att_status = "adjusted"
    elif late_minutes > 0 and early_leave_minutes > 0:
        att_status = "late_and_early"
    elif late_minutes > 0:
        att_status = "late"
    elif early_leave_minutes > 0:
        att_status = "early_leave"
    else:
        att_status = "present"

    return {
        "late_minutes": late_minutes,
        "early_leave_minutes": early_leave_minutes,
        "worked_minutes": worked_minutes,
        "overtime_minutes": overtime_minutes,
        "status": att_status,
    }


def serialize_attendance_record(doc: dict, tz: ZoneInfo, member_map: dict | None = None) -> dict:
    uid = str(doc["user_id"])
    mem = (member_map or {}).get(uid) or {}
    in_utc = _ensure_utc(doc.get("check_in_at"))
    out_utc = _ensure_utc(doc.get("check_out_at"))

    return {
        "id": str(doc["_id"]),
        "organization_id": str(doc["organization_id"]),
        "user_id": uid,
        "full_name": mem.get("user_full_name") or doc.get("user_full_name", ""),
        "email": mem.get("user_email") or doc.get("user_email", ""),
        "role": mem.get("role", ""),
        "work_date": doc.get("work_date", ""),
        "schedule_snapshot": doc.get("schedule_snapshot") or {},
        "check_in_at_utc": in_utc.isoformat() if in_utc else None,
        "check_out_at_utc": out_utc.isoformat() if out_utc else None,
        "check_in_local": _format_local(in_utc, tz),
        "check_out_local": _format_local(out_utc, tz),
        "late_minutes": int(doc.get("late_minutes", 0)),
        "early_leave_minutes": int(doc.get("early_leave_minutes", 0)),
        "worked_minutes": int(doc.get("worked_minutes", 0)),
        "overtime_minutes": int(doc.get("overtime_minutes", 0)),
        "status": doc.get("status", "present"),
        "note": doc.get("note", ""),
        "audit_trail": doc.get("audit_trail") or [],
    }


def sync_personal_bird_valid_days(db, org_id: ObjectId, user_id: str) -> None:
    count = db["attendance_records"].count_documents({
        "organization_id": org_id,
        "user_id": str(user_id),
        "check_in_at": {"$ne": None},
    })
    stage = "egg"
    if count >= 90:
        stage = "special"
    elif count >= 30:
        stage = "adult"
    elif count >= 7:
        stage = "chick"
    db["personal_birds"].update_one(
        {"user_id": str(user_id)},
        {"$set": {"valid_work_days": count, "stage": stage, "updated_at": utc_now()}},
    )
    today = datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).date()
    streak_state = db["streak_states"].find_one({"user_id": str(user_id)}) or {"current": 0, "longest": 0, "last_valid_date": None}
    last_date = streak_state.get("last_valid_date")
    current = int(streak_state.get("current", 0))
    if last_date:
        try:
            last = datetime.strptime(str(last_date), "%Y-%m-%d").date()
            current = current + 1 if (today - last).days == 1 else (1 if (today - last).days != 0 else current)
        except ValueError:
            current = 1
    else:
        current = 1
    longest = max(int(streak_state.get("longest", 0)), current)
    db["streak_states"].update_one(
        {"user_id": str(user_id)},
        {"$set": {"current": current, "longest": longest, "last_valid_date": today.isoformat(), "updated_at": utc_now()}},
        upsert=True,
    )
    event_key = f"attendance-valid:{today.isoformat()}:{user_id}"
    if not db["exp_events"].find_one({"event_key": event_key}):
        amount = 10
        db["exp_events"].insert_one({
            "user_id": str(user_id),
            "organization_id": org_id,
            "event_type": "valid_attendance",
            "event_key": event_key,
            "amount": amount,
            "created_at": utc_now(),
        })
        db["personal_birds"].update_one({"user_id": str(user_id)}, {"$inc": {"exp": amount}})
        company_bird = db["company_birds"].find_one({"organization_id": org_id})
        if company_bird:
            contributors = company_bird.get("contributors", {})
            contributors[str(user_id)] = int(contributors.get(str(user_id), 0)) + amount
            db["company_birds"].update_one(
                {"_id": company_bird["_id"]},
                {"$inc": {"exp": amount}, "$set": {"contributors": contributors, "updated_at": utc_now()}},
            )


def perform_check_in(db, *, org: dict, membership: dict, client_request_id: str | None = None, note: str = "") -> dict:
    ensure_attendance_indexes(db)
    org_id = org["_id"]
    user_id = str(membership["user_id"])
    tz = _get_org_zone(org)

    now_utc = utc_now()
    work_date_str = now_utc.astimezone(tz).date().isoformat()
    schedule = resolve_user_schedule_for_date(db, org, user_id, work_date_str)
    schedule_snap = serialize_schedule(schedule)

    existing = db["attendance_records"].find_one({
        "organization_id": org_id,
        "user_id": user_id,
        "work_date": work_date_str,
    })

    # Idempotent nếu retry do mất mạng cùng client_request_id
    if existing and client_request_id and existing.get("client_check_in_id") == client_request_id:
        return serialize_attendance_record(existing, tz, {user_id: membership})

    if existing and existing.get("check_in_at"):
        raise ValueError("Bạn đã check-in cho ngày làm việc hôm nay rồi.")

    metrics = evaluate_attendance_metrics(
        work_date_str=work_date_str,
        schedule=schedule,
        tz=tz,
        check_in_utc=now_utc,
        check_out_utc=existing.get("check_out_at") if existing else None,
    )

    audit_entry = {
        "action": "check_in",
        "at_utc": now_utc.isoformat(),
        "actor_id": user_id,
        "detail": f"Check-in lúc {now_utc.astimezone(tz).strftime('%H:%M:%S')}",
    }

    if existing:
        db["attendance_records"].update_one(
            {"_id": existing["_id"]},
            {
                "$set": {
                    "check_in_at": now_utc,
                    "client_check_in_id": client_request_id,
                    "schedule_id": schedule["_id"],
                    "schedule_snapshot": schedule_snap,
                    **metrics,
                    "note": note.strip() or existing.get("note", ""),
                    "updated_at": now_utc,
                },
                "$push": {"audit_trail": audit_entry},
            },
        )
        saved = db["attendance_records"].find_one({"_id": existing["_id"]})
        sync_personal_bird_valid_days(db, org_id, user_id)
        return serialize_attendance_record(saved, tz, {user_id: membership})

    doc = {
        "organization_id": org_id,
        "user_id": user_id,
        "user_full_name": membership.get("user_full_name", ""),
        "user_email": membership.get("user_email", ""),
        "work_date": work_date_str,
        "schedule_id": schedule["_id"],
        "schedule_snapshot": schedule_snap,
        "check_in_at": now_utc,
        "check_out_at": None,
        "client_check_in_id": client_request_id,
        "client_check_out_id": None,
        **metrics,
        "note": note.strip(),
        "audit_trail": [audit_entry],
        "created_at": now_utc,
        "updated_at": now_utc,
    }
    try:
        res = db["attendance_records"].insert_one(doc)
        doc["_id"] = res.inserted_id
        sync_personal_bird_valid_days(db, org_id, user_id)
        return serialize_attendance_record(doc, tz, {user_id: membership})
    except DuplicateKeyError:
        dup = db["attendance_records"].find_one({
            "organization_id": org_id,
            "user_id": user_id,
            "work_date": work_date_str,
        })
        if dup and client_request_id and dup.get("client_check_in_id") == client_request_id:
            return serialize_attendance_record(dup, tz, {user_id: membership})
        raise ValueError("Bạn đã check-in cho ngày làm việc hôm nay rồi.")


def perform_check_out(db, *, org: dict, membership: dict, client_request_id: str | None = None, note: str = "") -> dict:
    ensure_attendance_indexes(db)
    org_id = org["_id"]
    user_id = str(membership["user_id"])
    tz = _get_org_zone(org)

    now_utc = utc_now()
    work_date_str = now_utc.astimezone(tz).date().isoformat()
    existing = db["attendance_records"].find_one({
        "organization_id": org_id,
        "user_id": user_id,
        "work_date": work_date_str,
    })

    if existing and client_request_id and existing.get("client_check_out_id") == client_request_id:
        return serialize_attendance_record(existing, tz, {user_id: membership})

    if not existing or not existing.get("check_in_at"):
        raise ValueError("Bạn chưa check-in hôm nay. Vui lòng gửi yêu cầu điều chỉnh chấm công nếu quên check-in.")

    if existing.get("check_out_at"):
        raise ValueError("Bạn đã check-out cho ngày làm việc hôm nay rồi.")

    in_utc = _ensure_utc(existing["check_in_at"])
    if now_utc < in_utc:
        raise ValueError("Thời gian check-out không hợp lệ (nhỏ hơn giờ check-in).")

    schedule = existing.get("schedule_snapshot") or resolve_user_schedule_for_date(db, org, user_id, work_date_str)
    metrics = evaluate_attendance_metrics(
        work_date_str=work_date_str,
        schedule=schedule,
        tz=tz,
        check_in_utc=in_utc,
        check_out_utc=now_utc,
        approved_ot_minutes=int(existing.get("overtime_minutes", 0)),
    )

    audit_entry = {
        "action": "check_out",
        "at_utc": now_utc.isoformat(),
        "actor_id": user_id,
        "detail": f"Check-out lúc {now_utc.astimezone(tz).strftime('%H:%M:%S')}",
    }

    db["attendance_records"].update_one(
        {"_id": existing["_id"]},
        {
            "$set": {
                "check_out_at": now_utc,
                "client_check_out_id": client_request_id,
                **metrics,
                "note": note.strip() or existing.get("note", ""),
                "updated_at": now_utc,
            },
            "$push": {"audit_trail": audit_entry},
        },
    )
    updated = db["attendance_records"].find_one({"_id": existing["_id"]})
    return serialize_attendance_record(updated, tz, {user_id: membership})


def get_scoped_user_ids(db, *, org_id: ObjectId, actor_user_id: str, actor_role: str) -> set[str]:
    memberships = list(db["memberships"].find({"organization_id": org_id}))
    profiles = {
        str(p["user_id"]): p
        for p in db["employee_profiles"].find({"organization_id": org_id})
    }
    allowed = set()
    for mem in memberships:
        uid = str(mem["user_id"])
        if can_user_access_employee_record(
            db,
            org_id=org_id,
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            target_user_id=uid,
            target_profile=profiles.get(uid),
        ):
            allowed.add(uid)
    return allowed


def list_attendance_records(
    db,
    *,
    org: dict,
    actor_user_id: str,
    actor_role: str,
    filters: dict | None = None,
) -> list[dict]:
    ensure_attendance_indexes(db)
    filters = filters or {}
    org_id = org["_id"]
    tz = _get_org_zone(org)
    today_local_str = utc_now().astimezone(tz).date().isoformat()

    allowed_user_ids = get_scoped_user_ids(
        db, org_id=org_id, actor_user_id=actor_user_id, actor_role=actor_role
    )
    if not allowed_user_ids:
        return []

    target_user_id = (filters.get("user_id") or "").strip()
    if target_user_id:
        if target_user_id not in allowed_user_ids:
            raise PermissionError("Bạn không có quyền xem dữ liệu chấm công ngoài phạm vi quản lý.")
        query_user_ids = [target_user_id]
    else:
        query_user_ids = list(allowed_user_ids)

    query: dict = {
        "organization_id": org_id,
        "user_id": {"$in": query_user_ids},
    }

    month_str = (filters.get("month") or "").strip()
    date_from = (filters.get("date_from") or "").strip()
    date_to = (filters.get("date_to") or "").strip()

    if month_str:
        query["work_date"] = {"$regex": f"^{month_str}-"}
    elif date_from or date_to:
        date_q = {}
        if date_from:
            date_q["$gte"] = date_from
        if date_to:
            date_q["$lte"] = date_to
        query["work_date"] = date_q

    member_map = {
        str(m["user_id"]): m
        for m in db["memberships"].find({"organization_id": org_id})
    }

    raw_items = list(db["attendance_records"].find(query).sort([("work_date", DESCENDING), ("user_id", ASCENDING)]))
    status_filter = (filters.get("status") or "").strip()

    results = []
    for doc in raw_items:
        # Tự động phát hiện thiếu lượt check-out nếu đã qua ngày làm việc
        if doc.get("check_in_at") and not doc.get("check_out_at") and doc.get("work_date", "") < today_local_str:
            if doc.get("status") != "missing_checkout":
                db["attendance_records"].update_one(
                    {"_id": doc["_id"]},
                    {"$set": {"status": "missing_checkout", "updated_at": utc_now()}},
                )
                doc["status"] = "missing_checkout"

        item = serialize_attendance_record(doc, tz, member_map)
        if status_filter and item["status"] != status_filter:
            continue
        results.append(item)

    return results


def build_attendance_statistics(records: list[dict]) -> dict:
    total_days = len(records)
    present_days = sum(1 for r in records if r["status"] in {"present", "adjusted"})
    late_days = sum(1 for r in records if r["late_minutes"] > 0)
    early_leave_days = sum(1 for r in records if r["early_leave_minutes"] > 0)
    missing_days = sum(1 for r in records if r["status"] in {"missing_checkout", "missing_checkin"})
    total_worked_minutes = sum(r["worked_minutes"] for r in records)
    total_overtime_minutes = sum(r["overtime_minutes"] for r in records)

    return {
        "total_records": total_days,
        "present_days": present_days,
        "late_days": late_days,
        "early_leave_days": early_leave_days,
        "missing_attendance_days": missing_days,
        "total_worked_hours": round(total_worked_minutes / 60, 2),
        "total_overtime_hours": round(total_overtime_minutes / 60, 2),
    }


def create_correction_request(db, *, org: dict, membership: dict, data: dict) -> dict:
    ensure_attendance_indexes(db)
    org_id = org["_id"]
    user_id = str(membership["user_id"])
    tz = _get_org_zone(org)

    work_date = (data.get("work_date") or "").strip()
    request_type = (data.get("request_type") or "").strip()
    reason = (data.get("reason") or "").strip()

    if not work_date or request_type not in {
        "missing_checkin",
        "missing_checkout",
        "time_adjustment",
        "overtime",
    }:
        raise ValueError("Ngày làm việc và loại yêu cầu điều chỉnh không hợp lệ.")
    datetime.strptime(work_date, "%Y-%m-%d")

    if len(reason) < 5:
        raise ValueError("Vui lòng nhập lý do điều chỉnh tối thiểu 5 ký tự.")

    req_in = _parse_iso_to_utc(data.get("requested_check_in_at"))
    req_out = _parse_iso_to_utc(data.get("requested_check_out_at"))
    req_ot = max(0, int(data.get("requested_overtime_minutes") or 0))

    if request_type in {"missing_checkin", "time_adjustment"} and not req_in:
        raise ValueError("Vui lòng chọn thời gian vào đề xuất.")
    if request_type in {"missing_checkout", "time_adjustment"} and not req_out:
        raise ValueError("Vui lòng chọn thời gian ra đề xuất.")
    if req_in and req_out and req_out <= req_in:
        raise ValueError("Thời gian ra đề xuất phải lớn hơn thời gian vào.")
    if request_type == "overtime" and req_ot <= 0:
        raise ValueError("Số phút làm thêm (OT) phải lớn hơn 0.")

    existing_att = db["attendance_records"].find_one({
        "organization_id": org_id,
        "user_id": user_id,
        "work_date": work_date,
    })

    now = utc_now()
    doc = {
        "organization_id": org_id,
        "user_id": user_id,
        "user_full_name": membership.get("user_full_name", ""),
        "user_email": membership.get("user_email", ""),
        "attendance_id": existing_att["_id"] if existing_att else None,
        "work_date": work_date,
        "request_type": request_type,
        "requested_check_in_at": req_in,
        "requested_check_out_at": req_out,
        "requested_overtime_minutes": req_ot,
        "reason": reason,
        "status": "pending",
        "reviewed_by": None,
        "reviewed_at": None,
        "review_note": "",
        "created_at": now,
        "updated_at": now,
    }
    res = db["attendance_corrections"].insert_one(doc)
    doc["_id"] = res.inserted_id
    return serialize_correction(doc, tz)


def serialize_correction(doc: dict, tz: ZoneInfo) -> dict:
    return {
        "id": str(doc["_id"]),
        "organization_id": str(doc["organization_id"]),
        "user_id": str(doc["user_id"]),
        "user_full_name": doc.get("user_full_name", ""),
        "user_email": doc.get("user_email", ""),
        "work_date": doc.get("work_date", ""),
        "request_type": doc.get("request_type", ""),
        "requested_check_in_local": _format_local(doc.get("requested_check_in_at"), tz),
        "requested_check_out_local": _format_local(doc.get("requested_check_out_at"), tz),
        "requested_overtime_minutes": int(doc.get("requested_overtime_minutes", 0)),
        "reason": doc.get("reason", ""),
        "status": doc.get("status", "pending"),
        "reviewed_by": doc.get("reviewed_by"),
        "review_note": doc.get("review_note", ""),
        "created_at": _format_local(doc.get("created_at"), tz),
    }


def list_corrections(db, *, org: dict, actor_user_id: str, actor_role: str, status_filter: str = "") -> list[dict]:
    org_id = org["_id"]
    tz = _get_org_zone(org)
    allowed_ids = get_scoped_user_ids(db, org_id=org_id, actor_user_id=actor_user_id, actor_role=actor_role)
    query: dict = {
        "organization_id": org_id,
        "user_id": {"$in": list(allowed_ids)},
    }
    if status_filter in {"pending", "approved", "rejected"}:
        query["status"] = status_filter
    docs = list(db["attendance_corrections"].find(query).sort("created_at", DESCENDING))
    return [serialize_correction(d, tz) for d in docs]


def review_correction_request(
    db,
    *,
    org: dict,
    actor_user_id: str,
    actor_role: str,
    correction_id: str,
    approve: bool,
    review_note: str = "",
) -> dict:
    if not ObjectId.is_valid(correction_id):
        raise ValueError("Correction ID không hợp lệ.")
    org_id = org["_id"]
    tz = _get_org_zone(org)
    corr_oid = ObjectId(correction_id)
    corr = db["attendance_corrections"].find_one({"_id": corr_oid, "organization_id": org_id})
    if not corr:
        raise LookupError("Không tìm thấy yêu cầu điều chỉnh chấm công.")
    if corr.get("status") != "pending":
        raise ValueError("Yêu cầu này đã được xử lý trước đó.")

    target_user_id = str(corr["user_id"])
    if target_user_id == str(actor_user_id) and actor_role not in {"owner", "company_admin"}:
        raise PermissionError("Bạn không thể tự phê duyệt yêu cầu điều chỉnh của chính mình.")

    allowed_ids = get_scoped_user_ids(db, org_id=org_id, actor_user_id=actor_user_id, actor_role=actor_role)
    if target_user_id not in allowed_ids:
        raise PermissionError("Bạn không có quyền phê duyệt cho nhân viên ngoài phạm vi quản lý.")

    now = utc_now()
    new_status = "approved" if approve else "rejected"

    if approve:
        work_date = corr["work_date"]
        schedule = resolve_user_schedule_for_date(db, org, target_user_id, work_date)
        att = db["attendance_records"].find_one({
            "organization_id": org_id,
            "user_id": target_user_id,
            "work_date": work_date,
        })

        final_in = _ensure_utc(corr.get("requested_check_in_at")) or (_ensure_utc(att.get("check_in_at")) if att else None)
        final_out = _ensure_utc(corr.get("requested_check_out_at")) or (_ensure_utc(att.get("check_out_at")) if att else None)
        approved_ot = int(corr.get("requested_overtime_minutes") or 0)
        if att:
            approved_ot = max(approved_ot, int(att.get("overtime_minutes", 0)))

        metrics = evaluate_attendance_metrics(
            work_date_str=work_date,
            schedule=schedule,
            tz=tz,
            check_in_utc=final_in,
            check_out_utc=final_out,
            approved_ot_minutes=approved_ot,
            is_adjusted=True,
        )

        audit_entry = {
            "action": "correction_approved",
            "at_utc": now.isoformat(),
            "actor_id": str(actor_user_id),
            "correction_id": str(corr_oid),
            "before": {
                "check_in_at": _ensure_utc(att.get("check_in_at")).isoformat() if att and att.get("check_in_at") else None,
                "check_out_at": _ensure_utc(att.get("check_out_at")).isoformat() if att and att.get("check_out_at") else None,
                "overtime_minutes": att.get("overtime_minutes", 0) if att else 0,
            },
            "after": {
                "check_in_at": final_in.isoformat() if final_in else None,
                "check_out_at": final_out.isoformat() if final_out else None,
                "overtime_minutes": metrics["overtime_minutes"],
            },
            "detail": f"Phê duyệt điều chỉnh ({corr.get('request_type')}): {review_note.strip() or corr.get('reason', '')}",
        }

        if att:
            db["attendance_records"].update_one(
                {"_id": att["_id"]},
                {
                    "$set": {
                        "check_in_at": final_in,
                        "check_out_at": final_out,
                        **metrics,
                        "updated_at": now,
                    },
                    "$push": {"audit_trail": audit_entry},
                },
            )
        else:
            db["attendance_records"].insert_one({
                "organization_id": org_id,
                "user_id": target_user_id,
                "user_full_name": corr.get("user_full_name", ""),
                "user_email": corr.get("user_email", ""),
                "work_date": work_date,
                "schedule_id": schedule["_id"],
                "schedule_snapshot": serialize_schedule(schedule),
                "check_in_at": final_in,
                "check_out_at": final_out,
                "client_check_in_id": None,
                "client_check_out_id": None,
                **metrics,
                "note": corr.get("reason", ""),
                "audit_trail": [audit_entry],
                "created_at": now,
                "updated_at": now,
            })

    db["attendance_corrections"].update_one(
        {"_id": corr_oid},
        {
            "$set": {
                "status": new_status,
                "reviewed_by": str(actor_user_id),
                "reviewed_at": now,
                "review_note": review_note.strip(),
                "updated_at": now,
            }
        },
    )
    updated_corr = db["attendance_corrections"].find_one({"_id": corr_oid})
    return serialize_correction(updated_corr, tz)


def export_attendance_excel(org: dict, records: list[dict], stats: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "ChamCong"

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws.append([f"BÁO CÁO CHẤM CÔNG - {org.get('name', '').upper()}"])
    ws["A1"].font = Font(size=14, bold=True)
    ws.append([
        f"Tổng lượt: {stats['total_records']} | Đúng giờ/Điều chỉnh: {stats['present_days']} | "
        f"Đi muộn: {stats['late_days']} | Về sớm: {stats['early_leave_days']} | "
        f"Thiếu lượt: {stats['missing_attendance_days']} | Tổng giờ công: {stats['total_worked_hours']}h | "
        f"OT: {stats['total_overtime_hours']}h"
    ])
    ws.append([])

    headers = [
        "Ngày làm việc",
        "Họ và tên",
        "Email",
        "Ca làm việc",
        "Giờ vào (Local)",
        "Giờ ra (Local)",
        "Đi muộn (phút)",
        "Về sớm (phút)",
        "Giờ công (phút)",
        "Tăng ca OT (phút)",
        "Trạng thái",
        "Ghi chú",
    ]
    ws.append(headers)
    header_row = ws.max_row
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=header_row, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r in records:
        sch = r.get("schedule_snapshot") or {}
        sch_label = f"{sch.get('name', '')} ({sch.get('start_time', '')}-{sch.get('end_time', '')})"
        ws.append([
            r.get("work_date", ""),
            r.get("full_name", ""),
            r.get("email", ""),
            sch_label,
            r.get("check_in_local") or "",
            r.get("check_out_local") or "",
            r.get("late_minutes", 0),
            r.get("early_leave_minutes", 0),
            r.get("worked_minutes", 0),
            r.get("overtime_minutes", 0),
            r.get("status", ""),
            r.get("note", ""),
        ])

    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 4, 14), 38)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()