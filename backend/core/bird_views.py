from datetime import datetime, timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response
from pymongo import ReturnDocument

from core.mongo import get_mongo_database
from core.permissions.jwt_auth import jwt_required


def _utc_now():
    return datetime.now(timezone.utc)


def _serialize(doc):
    exp = int(doc.get("exp", 0))
    level = exp // 100 + 1
    return {
        "id": str(doc["_id"]),
        "user_id": str(doc["user_id"]),
        "name": doc["name"],
        "species": doc["species"],
        "stage": doc["stage"],
        "exp": exp,
        "level": level,
        "energy": int(doc.get("energy", 100)),
        "hunger": int(doc.get("hunger", 100)),
        "happiness": int(doc.get("happiness", 100)),
        "valid_work_days": int(doc.get("valid_work_days", 0)),
        "history": doc.get("history", [])[-20:],
    }


@api_view(["GET", "POST"])
@jwt_required
def personal_bird(request):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])
    collection = db["personal_birds"]
    collection.create_index("user_id", unique=True)
    bird = collection.find_one({"user_id": user_id})

    if request.method == "POST":
        if bird:
            return Response({"success": False, "message": "Chim cá nhân đã tồn tại."}, status=400)
        name = (request.data.get("name") or "").strip()
        species = (request.data.get("species") or "sparrow").strip()
        if len(name) < 2:
            return Response({"success": False, "message": "Tên chim phải có ít nhất 2 ký tự."}, status=400)
        if species not in {"sparrow", "parrot", "owl", "phoenix"}:
            return Response({"success": False, "message": "Loài chim không hợp lệ."}, status=400)
        doc = {
            "user_id": user_id,
            "name": name,
            "species": species,
            "stage": "egg",
            "exp": 0,
            "energy": 100,
            "hunger": 100,
            "happiness": 100,
            "valid_work_days": 0,
            "history": [{"action": "bird_created", "at": _utc_now().isoformat()}],
            "created_at": _utc_now(),
            "updated_at": _utc_now(),
        }
        res = collection.insert_one(doc)
        doc["_id"] = res.inserted_id
        bird = doc

    if not bird:
        return Response({"success": True, "bird": None})
    return Response({"success": True, "bird": _serialize(bird)})


@api_view(["PATCH"])
@jwt_required
def personal_bird_update(request):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])
    name = (request.data.get("name") or "").strip()
    if not 2 <= len(name) <= 24:
        return Response({"success": False, "message": "Tên chim phải từ 2 đến 24 ký tự."}, status=400)
    result = db["personal_birds"].find_one_and_update(
        {"user_id": user_id},
        {"$set": {"name": name, "updated_at": _utc_now()}},
        return_document=ReturnDocument.AFTER,
    )
    if not result:
        return Response({"success": False, "message": "Chưa khởi tạo chim cá nhân."}, status=404)
    return Response({"success": True, "message": "Đổi tên chim thành công.", "bird": _serialize(result)})


@api_view(["POST"])
@jwt_required
def personal_bird_interaction(request):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])
    bird = db["personal_birds"].find_one({"user_id": user_id})
    if not bird:
        return Response({"success": False, "message": "Chưa khởi tạo chim cá nhân."}, status=404)
    action = (request.data.get("action") or "").strip().lower()
    if action not in {"feed", "play", "care"}:
        return Response({"success": False, "message": "Hành động tương tác không hợp lệ."}, status=400)
    now = _utc_now()
    event_key = f"{action}:{now.date().isoformat()}"
    history = bird.get("history", [])
    if any(str(item.get("event_key")) == event_key for item in history):
        return Response({"success": False, "message": "Hành động này đã được thực hiện trong ngày."}, status=400)
    changes = {
        "feed": {"hunger": 20, "exp": 5},
        "play": {"happiness": 20, "energy": -10, "exp": 8},
        "care": {"energy": 10, "happiness": 10, "exp": 6},
    }[action]
    updates = {}
    for key in ("hunger", "happiness", "energy"):
        if key in changes:
            updates[key] = min(100, max(0, int(bird.get(key, 100)) + changes[key]))
    exp = int(bird.get("exp", 0)) + int(changes["exp"])
    updates["exp"] = exp
    updates["valid_work_days"] = int(bird.get("valid_work_days", 0))
    if updates["valid_work_days"] >= 90:
        updates["stage"] = "special"
    elif updates["valid_work_days"] >= 30:
        updates["stage"] = "adult"
    elif updates["valid_work_days"] >= 7:
        updates["stage"] = "chick"
    updates["updated_at"] = now
    history.append({"action": action, "event_key": event_key, "exp_gained": changes["exp"], "at": now.isoformat()})
    updates["history"] = history[-100:]
    db["personal_birds"].update_one({"_id": bird["_id"]}, {"$set": updates})
    return Response({"success": True, "message": "Tương tác chim thành công.", "bird": _serialize(db["personal_birds"].find_one({"_id": bird["_id"]}))})
