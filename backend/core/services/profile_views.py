
from datetime import datetime, timezone
import os
import uuid

from django.conf import settings

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.mongo import get_mongo_database
from core.permissions.jwt_auth import jwt_required


def serialize_user(user):
    if not user:
        return None

    return {
        "id": str(user["_id"]),
        "email": user.get("email", ""),
        "full_name": user.get("full_name", ""),
        "phone": user.get("phone", ""),
        "avatar": user.get("avatar", ""),
        "is_active": user.get("is_active", True),
        "is_verified": user.get("is_verified", False),
        "auth_provider": user.get("auth_provider", "password"),
        "created_at": (
            user["created_at"].isoformat()
            if user.get("created_at")
            else None
        ),
        "updated_at": (
            user["updated_at"].isoformat()
            if user.get("updated_at")
            else None
        ),
    }


@api_view(["GET"])
@jwt_required
def profile_detail(request):
    user = request.current_user

    return Response({
        "success": True,
        "user": serialize_user(user),
    })


@api_view(["PATCH"])
@jwt_required
def update_profile(request):
    user = request.current_user

    full_name = request.data.get("full_name")
    phone = request.data.get("phone")
    avatar = request.data.get("avatar")

    updates = {}

    # Họ tên
    if full_name is not None:
        if not isinstance(full_name, str):
            return Response(
                {"success": False, "message": "Họ tên không hợp lệ."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        full_name = full_name.strip()

        if not 2 <= len(full_name) <= 100:
            return Response(
                {
                    "success": False,
                    "message": "Họ tên phải từ 2 đến 100 ký tự.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        updates["full_name"] = full_name

    # Số điện thoại
    if phone is not None:
        if not isinstance(phone, str):
            return Response(
                {"success": False, "message": "Số điện thoại không hợp lệ."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        phone = phone.strip()

        if len(phone) > 20:
            return Response(
                {
                    "success": False,
                    "message": "Số điện thoại tối đa 20 ký tự.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        updates["phone"] = phone

    # Avatar URL
    if avatar is not None:
        if not isinstance(avatar, str):
            return Response(
                {"success": False, "message": "Avatar không hợp lệ."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        avatar = avatar.strip()

        if len(avatar) > 500:
            return Response(
                {
                    "success": False,
                    "message": "Đường dẫn avatar quá dài.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        updates["avatar"] = avatar

    if not updates:
        return Response(
            {
                "success": False,
                "message": "Không có thông tin nào cần cập nhật.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    updates["updated_at"] = datetime.now(timezone.utc)

    db = get_mongo_database()

    result = db["users"].update_one(
        {"_id": user["_id"]},
        {"$set": updates},
    )

    if result.matched_count == 0:
        return Response(
            {
                "success": False,
                "message": "Tài khoản không tồn tại.",
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    updated_user = db["users"].find_one({
        "_id": user["_id"],
    })

    return Response({
        "success": True,
        "message": "Cập nhật hồ sơ thành công.",
        "user": serialize_user(updated_user),
    })


@api_view(["POST", "DELETE"])
@jwt_required
def avatar_update(request):
    db = get_mongo_database()
    user = request.current_user

    if request.method == "DELETE":
        db["users"].update_one(
            {"_id": user["_id"]},
            {"$set": {"avatar": "", "updated_at": datetime.now(timezone.utc)}},
        )
        return Response({"success": True, "message": "Đã đặt lại avatar mặc định.", "avatar": ""})

    uploaded = request.FILES.get("avatar")
    if not uploaded:
        return Response({"success": False, "message": "Vui lòng chọn ảnh avatar."}, status=400)

    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if getattr(uploaded, "content_type", "") not in allowed_types:
        return Response({"success": False, "message": "Chỉ hỗ trợ JPG, PNG hoặc WEBP."}, status=400)
    if uploaded.size > 3 * 1024 * 1024:
        return Response({"success": False, "message": "Ảnh phải nhỏ hơn 3 MB."}, status=400)

    extension = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
    }[uploaded.content_type]
    directory = os.path.join(settings.MEDIA_ROOT, "avatars")
    os.makedirs(directory, exist_ok=True)
    filename = f"{user['_id']}_{uuid.uuid4().hex}{extension}"
    path = os.path.join(directory, filename)
    with open(path, "wb+") as destination:
        for chunk in uploaded.chunks():
            destination.write(chunk)

    old_avatar = user.get("avatar", "")
    if old_avatar.startswith(f"{settings.MEDIA_URL}avatars/"):
        old_name = old_avatar.rsplit("/", 1)[-1]
        old_path = os.path.join(directory, old_name)
        if os.path.isfile(old_path):
            try:
                os.remove(old_path)
            except OSError:
                pass

    avatar_url = f"{settings.MEDIA_URL}avatars/{filename}"
    db["users"].update_one(
        {"_id": user["_id"]},
        {"$set": {"avatar": avatar_url, "updated_at": datetime.now(timezone.utc)}},
    )
    return Response({"success": True, "message": "Cập nhật avatar thành công.", "avatar": avatar_url})
