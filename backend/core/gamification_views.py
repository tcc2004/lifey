
from datetime import datetime, timezone

import requests

from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.conf import settings

from core.mongo import get_mongo_database
from core.permissions.jwt_auth import jwt_required
from core.permissions.rbac import get_org_and_active_membership
from core.services.notification_service import create_notification
from core.ai.gemini_service import generate_lifey_answer


def utc_now():
    return datetime.now(timezone.utc)


def notify(db, user_id, org_id, kind, title, content):
    return create_notification(
        db,
        user_id=str(user_id),
        organization_id=str(org_id) if org_id else None,
        kind=kind,
        title=title,
        content=content,
    )


@api_view(["GET", "POST"])
@jwt_required
def company_bird(request, organization_id):
    db = get_mongo_database()
    org, membership = get_org_and_active_membership(
        db,
        organization_id,
        str(request.current_user["_id"])
    )

    birds = db["company_birds"]
    bird = birds.find_one({"organization_id": org["_id"]})

    if request.method == "POST":
        if membership["role"] not in {"owner", "company_admin"}:
            return Response({
                "success": False,
                "message": "Chỉ Owner hoặc Company Admin được khởi tạo chim công ty."
            }, status=403)

        if bird:
            return Response({
                "success": False,
                "message": "Chim công ty đã tồn tại."
            }, status=400)

        name = (request.data.get("name") or "").strip()

        if len(name) < 2:
            return Response({
                "success": False,
                "message": "Tên chim công ty phải có ít nhất 2 ký tự."
            }, status=400)

        doc = {
            "organization_id": org["_id"],
            "name": name,
            "stage": "egg",
            "exp": 0,
            "level": 1,
            "contributors": {},
            "history": [{
                "action": "company_bird_created",
                "at": utc_now().isoformat()
            }],
            "created_at": utc_now(),
            "updated_at": utc_now(),
        }

        res = birds.insert_one(doc)
        doc["_id"] = res.inserted_id
        bird = doc

    if not bird:
        return Response({
            "success": True,
            "bird": None
        })

    exp = int(bird.get("exp", 0))

    return Response({
        "success": True,
        "bird": {
            "id": str(bird["_id"]),
            "organization_id": str(bird["organization_id"]),
            "name": bird["name"],
            "stage": bird.get("stage", "egg"),
            "exp": exp,
            "level": exp // 500 + 1,
            "contributors": bird.get("contributors", {}),
            "history": bird.get("history", [])[-20:],
        }
    })


@api_view(["GET"])
@jwt_required
def gamification_state(request):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])

    bird = db["personal_birds"].find_one({"user_id": user_id})

    events = list(
        db["exp_events"]
        .find({"user_id": user_id})
        .sort("created_at", -1)
        .limit(50)
    )

    streak = db["streak_states"].find_one({
        "user_id": user_id
    }) or {"current": 0, "longest": 0}

    missions = list(
        db["gamification_missions"]
        .find({"status": "active"})
        .limit(20)
    )

    if not missions:
        db["gamification_missions"].insert_many([
            {
                "title": "Chấm công đúng giờ",
                "kind": "daily_attendance",
                "target": 1,
                "reward_exp": 20,
                "status": "active",
                "created_at": utc_now()
            },
            {
                "title": "Giữ chuỗi 3 ngày",
                "kind": "daily_streak",
                "target": 3,
                "reward_exp": 50,
                "status": "active",
                "created_at": utc_now()
            },
            {
                "title": "Chăm sóc chim 3 lần",
                "kind": "bird_care",
                "target": 3,
                "reward_exp": 30,
                "status": "active",
                "created_at": utc_now()
            },
        ])

        missions = list(
            db["gamification_missions"]
            .find({"status": "active"})
            .limit(20)
        )

    for mission in missions:
        kind = mission["kind"]
        value = 0

        if kind == "daily_attendance":
            value = 1 if db["attendance_records"].find_one({
                "user_id": user_id,
                "check_in_at": {"$ne": None}
            }) else 0

        elif kind == "daily_streak":
            value = int(streak.get("current", 0))

        elif kind == "bird_care":
            value = sum(
                1
                for item in (bird or {}).get("history", [])
                if item.get("action") in {"feed", "play", "care"}
            )

        db["gamification_progress"].update_one(
            {
                "mission_id": mission["_id"],
                "user_id": user_id
            },
            {
                "$set": {
                    "value": value,
                    "updated_at": utc_now()
                }
            },
            upsert=True,
        )

    return Response({
        "success": True,
        "streak": {
            "current": int(streak.get("current", 0)),
            "longest": int(streak.get("longest", 0))
        },
        "exp_history": [{
            "id": str(event["_id"]),
            "event_type": event["event_type"],
            "amount": int(event["amount"]),
            "created_at": event["created_at"].isoformat(),
        } for event in events],
        "missions": [{
            "id": str(mission["_id"]),
            "title": mission["title"],
            "kind": mission["kind"],
            "target": int(mission["target"]),
            "reward_exp": int(mission.get("reward_exp", 0)),
        } for mission in missions],
        "bird": {
            "name": bird.get("name") if bird else None,
            "exp": int(bird.get("exp", 0)) if bird else 0,
            "stage": bird.get("stage", "egg") if bird else "egg",
        } if bird else None,
    })


@api_view(["POST"])
@jwt_required
def claim_mission(request, mission_id):
    db = get_mongo_database()

    from bson import ObjectId

    if not ObjectId.is_valid(mission_id):
        return Response({
            "success": False,
            "message": "Mission ID không hợp lệ."
        }, status=400)

    oid = ObjectId(mission_id)

    mission = db["gamification_missions"].find_one({
        "_id": oid,
        "status": "active"
    })

    if not mission:
        return Response({
            "success": False,
            "message": "Nhiệm vụ không tồn tại hoặc đã hết hạn."
        }, status=404)

    user_id = str(request.current_user["_id"])

    existing = db["mission_claims"].find_one({
        "mission_id": oid,
        "user_id": user_id
    })

    if existing:
        return Response({
            "success": False,
            "message": "Phần thưởng nhiệm vụ đã được nhận."
        }, status=400)

    progress = db["gamification_progress"].find_one({
        "mission_id": oid,
        "user_id": user_id
    }) or {}

    if int(progress.get("value", 0)) < int(mission["target"]):
        return Response({
            "success": False,
            "message": "Chưa đủ điều kiện hoàn thành nhiệm vụ."
        }, status=400)

    reward = int(mission.get("reward_exp", 0))

    db["mission_claims"].insert_one({
        "mission_id": oid,
        "user_id": user_id,
        "reward_exp": reward,
        "claimed_at": utc_now(),
    })

    db["exp_events"].insert_one({
        "user_id": user_id,
        "event_type": "mission_reward",
        "event_key": f"mission:{oid}",
        "amount": reward,
        "created_at": utc_now(),
    })

    db["personal_birds"].update_one(
        {"user_id": user_id},
        {"$inc": {"exp": reward}}
    )

    notify(
        db,
        user_id,
        None,
        "exp",
        "Nhận thưởng nhiệm vụ",
        f"Bạn nhận được {reward} EXP."
    )

    return Response({
        "success": True,
        "message": "Đã nhận thưởng nhiệm vụ.",
        "reward_exp": reward
    })


@api_view(["GET", "POST"])
@jwt_required
def notifications(request):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])

    if request.method == "POST":
        notification_id = (request.data.get("id") or "").strip()

        from bson import ObjectId

        if notification_id and ObjectId.is_valid(notification_id):
            db["notifications"].update_one(
                {
                    "_id": ObjectId(notification_id),
                    "user_id": user_id
                },
                {"$set": {"is_read": True}}
            )
        else:
            db["notifications"].update_many(
                {"user_id": user_id},
                {"$set": {"is_read": True}}
            )

        return Response({"success": True})

    items = list(
        db["notifications"]
        .find({"user_id": user_id})
        .sort("created_at", -1)
        .limit(100)
    )

    return Response({
        "success": True,
        "notifications": [{
            "id": str(item["_id"]),
            "kind": item["kind"],
            "title": item["title"],
            "content": item["content"],
            "is_read": bool(item.get("is_read", False)),
            "created_at": item["created_at"].isoformat(),
        } for item in items]
    })


@api_view(["GET"])
@jwt_required
def personal_dashboard(request):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])

    bird = db["personal_birds"].find_one({"user_id": user_id})
    streak = db["streak_states"].find_one({"user_id": user_id}) or {}

    unread = db["notifications"].count_documents({
        "user_id": user_id,
        "is_read": False
    })

    exp_total = sum(
        int(event["amount"])
        for event in db["exp_events"].find({"user_id": user_id})
    )

    return Response({
        "success": True,
        "dashboard": {
            "bird_exp": int(bird.get("exp", 0)) if bird else 0,
            "bird_stage": bird.get("stage", "egg") if bird else "egg",
            "streak": int(streak.get("current", 0)),
            "exp_total": exp_total,
            "unread_notifications": unread,
        }
    })


@api_view(["POST"])
@jwt_required
def ai_assistant(request):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])

    # 1. Kiểm tra câu hỏi
    prompt = (request.data.get("prompt") or "").strip()

    if not prompt:
        return Response({
            "success": False,
            "message": "Vui lòng nhập câu hỏi."
        }, status=400)

    if len(prompt) > 2000:
        return Response({
            "success": False,
            "message": "Câu hỏi tối đa 2000 ký tự."
        }, status=400)

    # 2. Lấy dữ liệu cá nhân từ MongoDB
    bird = db["personal_birds"].find_one({
        "user_id": user_id
    })

    streak = db["streak_states"].find_one({
        "user_id": user_id
    }) or {"current": 0}

    record = db["attendance_records"].find_one(
        {
            "user_id": user_id,
            "work_date": datetime.now().strftime("%Y-%m-%d")
        },
        sort=[("updated_at", -1)]
    )

    # 3. Xây dựng dữ liệu ngữ cảnh cho AI
    context = (
        "Dữ liệu cá nhân LIFEY được phép truy cập:\n"
        f"- Chim: {bird.get('name') if bird else 'chưa khởi tạo'}, "
        f"giai đoạn {bird.get('stage', 'egg') if bird else 'egg'}, "
        f"EXP {int(bird.get('exp', 0)) if bird else 0}.\n"
        f"- Chuỗi hoạt động: {int(streak.get('current', 0))} ngày.\n"
        f"- Chấm công hôm nay: "
        + (
            "đã check-in."
            if record and record.get("check_in_at")
            else "chưa có lượt check-in."
        )
        + "\nChỉ hỗ trợ thông tin LIFEY. "
        "Không được tự sửa dữ liệu, cộng EXP, phê duyệt đơn hoặc bịa dữ liệu."
    )

    # 4. Kiểm tra API Key
    api_key = getattr(settings, "GEMINI_API_KEY", "")

    if not api_key:
        return Response({
            "success": False,
            "message": "Chưa cấu hình Gemini API Key trên Backend."
        }, status=503)

    # 5. Gọi Gemini thông qua service riêng
    try:
        answer = generate_lifey_answer(
            prompt=prompt,
            context=context
        )

    except requests.Timeout:
        return Response({
            "success": False,
            "message": "Gemini phản hồi quá chậm. Vui lòng thử lại."
        }, status=504)

    except requests.HTTPError as exc:
        status_code = getattr(
            getattr(exc, "response", None),
            "status_code",
            None
        )

        if status_code == 429:
            return Response({
                "success": False,
                "message": "Gemini đang quá tải hoặc đã hết hạn mức sử dụng."
            }, status=429)

        if status_code in (400, 403, 404):
            return Response({
                "success": False,
                "message": "Gemini API Key, model hoặc cấu hình API không hợp lệ."
            }, status=502)

        return Response({
            "success": False,
            "message": "Gemini API gặp lỗi. Vui lòng thử lại."
        }, status=502)

    except requests.RequestException:
        return Response({
            "success": False,
            "message": "Không thể kết nối Gemini. Vui lòng thử lại."
        }, status=502)

    except ValueError as exc:
        return Response({
            "success": False,
            "message": str(exc)
        }, status=502)

    except Exception:
        return Response({
            "success": False,
            "message": "Đã xảy ra lỗi khi xử lý yêu cầu AI."
        }, status=500)

    # 6. Lưu lịch sử hội thoại
    db["ai_conversations"].insert_one({
        "user_id": user_id,
        "prompt": prompt[:1000],
        "answer": answer,
        "created_at": utc_now(),
    })

    # 7. Trả kết quả cho Frontend
    return Response({
        "success": True,
        "answer": answer
    })
