
import uuid
import secrets
import hashlib
from datetime import datetime, timedelta, timezone

import jwt
from bson import ObjectId
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from pymongo import ASCENDING
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, OperationFailure
from django.core.mail import send_mail
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

from core.mongo import get_mongo_database


def utc_now():
    return datetime.now(timezone.utc)


def users_collection():
    return get_mongo_database()["users"]


def sessions_collection():
    return get_mongo_database()["auth_sessions"]


def otp_collection():
    return get_mongo_database()["auth_otps"]


def ensure_auth_indexes():
    users = users_collection()
    desired_email_key = [("email", ASCENDING)]

    for existing in users.list_indexes():
        existing_key = list(existing["key"].items())
        existing_name = existing["name"]
        if existing_key == desired_email_key and existing_name != "unique_user_email":
            try:
                users.drop_index(existing_name)
            except OperationFailure:
                pass

    try:
        users.create_index(
            desired_email_key,
            unique=True,
            name="unique_user_email",
        )
    except OperationFailure as exc:
        raise RuntimeError(
            "Không thể chuẩn hóa index email duy nhất của người dùng."
        ) from exc

    sessions_collection().create_index(
        [("jti", ASCENDING)],
        unique=True,
        name="unique_session_jti",
    )

    sessions_collection().create_index(
        [("expires_at", ASCENDING)],
        expireAfterSeconds=0,
        name="session_expiration",
    )

    otp_collection().create_index(
        [("expires_at", ASCENDING)],
        expireAfterSeconds=0,
        name="otp_expiration",
    )
    otp_collection().create_index(
        [("email", ASCENDING), ("purpose", ASCENDING)],
        name="otp_email_purpose",
    )


def public_user(user):
    return {
        "id": str(user["_id"]),
        "email": user["email"],
        "full_name": user["full_name"],
        "is_active": user["is_active"],
        "is_verified": user.get("is_verified", True),
        "auth_provider": user.get("auth_provider", "password"),
        "phone": user.get("phone", ""),
        "avatar": user.get("avatar", ""),
        "created_at": user["created_at"].isoformat(),
    }


def create_tokens(user):
    now = utc_now()
    access_jti = str(uuid.uuid4())
    refresh_jti = str(uuid.uuid4())

    access_exp = now + timedelta(
        minutes=settings.JWT_ACCESS_TOKEN_MINUTES
    )

    refresh_exp = now + timedelta(
        days=settings.JWT_REFRESH_TOKEN_DAYS
    )

    common_claims = {
        "sub": str(user["_id"]),
        "iat": now,
    }

    access_token = jwt.encode(
        {
            **common_claims,
            "jti": access_jti,
            "type": "access",
            "exp": access_exp,
        },
        settings.JWT_SECRET_KEY,
        algorithm="HS256",
    )

    refresh_token = jwt.encode(
        {
            **common_claims,
            "jti": refresh_jti,
            "type": "refresh",
            "exp": refresh_exp,
        },
        settings.JWT_SECRET_KEY,
        algorithm="HS256",
    )

    sessions_collection().insert_one({
        "jti": refresh_jti,
        "user_id": str(user["_id"]),
        "revoked": False,
        "created_at": now,
        "expires_at": refresh_exp,
    })

    return {
        "access": access_token,
        "refresh": refresh_token,
        "token_type": "Bearer",
        "expires_in": int(
            settings.JWT_ACCESS_TOKEN_MINUTES * 60
        ),
    }


def register_user(email, password, full_name):
    email = email.strip().lower()
    full_name = full_name.strip()

    try:
        validate_email(email)
    except ValidationError:
        raise ValueError("Email không hợp lệ.")

    if len(password) < 8:
        raise ValueError("Mật khẩu phải có ít nhất 8 ký tự.")

    if len(full_name) < 2:
        raise ValueError("Họ và tên phải có ít nhất 2 ký tự.")

    user = {
        "email": email,
        "password": make_password(password),
        "full_name": full_name,
        "is_active": True,
        "is_verified": True,
        "auth_provider": "password",
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }


    try:
        result = users_collection().insert_one(user)
        user["_id"] = result.inserted_id

    except DuplicateKeyError:
        raise ValueError("Email này đã được đăng ký.")

    # Tạo Personal Workspace đúng một lần.
    from core.services.workspace_service import (
        get_or_create_personal_workspace,
    )

    get_or_create_personal_workspace(
        str(result.inserted_id)
    )

    result = {
        "user": public_user(user),
        "verification_required": False,
    }
    return result


def login_user(email, password):
    email = email.strip().lower()

    user = users_collection().find_one({
        "email": email
    })

    if not user or not check_password(
        password,
        user.get("password", ""),
    ):
        raise ValueError("Email hoặc mật khẩu không chính xác.")

    if user.get("auth_provider", "password") == "password" and (
        not user.get("is_active", False) or not user.get("is_verified", True)
    ):
        user = users_collection().find_one_and_update(
            {"_id": user["_id"]},
            {"$set": {
                "is_active": True,
                "is_verified": True,
                "updated_at": utc_now(),
            }},
            return_document=ReturnDocument.AFTER,
        )

    if not user.get("is_active", False):
        raise ValueError("Tài khoản đã bị vô hiệu hóa.")

    tokens = create_tokens(user)

    return {
        "user": public_user(user),
        "tokens": tokens,
    }


def _otp_hash(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def send_otp(email, purpose):
    email = email.strip().lower()
    now = utc_now()
    collection = otp_collection()

    recent_key = f"{purpose}:{email}"
    recent = collection.find_one({"key": recent_key, "kind": "rate"})
    if recent:
        window_start = recent.get("window_start")
        if isinstance(window_start, str):
            try:
                window_start = datetime.fromisoformat(window_start.replace("Z", "+00:00"))
            except ValueError:
                window_start = now
        if isinstance(window_start, datetime):
            if window_start.tzinfo is None:
                window_start = window_start.replace(tzinfo=timezone.utc)
            window_start = window_start.astimezone(timezone.utc)
        else:
            window_start = now
        window_end = window_start + timedelta(hours=1)
        if now < window_end and recent["send_count"] >= settings.OTP_RESEND_LIMIT:
            raise ValueError("Bạn đã gửi OTP quá nhiều lần. Vui lòng thử lại sau.")
        if now >= window_end:
            recent["send_count"] = 0
            recent["window_start"] = now
            collection.replace_one(
                {"key": recent_key, "kind": "rate"},
                {
                    "key": recent_key,
                    "kind": "rate",
                    "email": email,
                    "purpose": purpose,
                    "send_count": 1,
                    "window_start": now,
                    "expires_at": now + timedelta(hours=1),
                },
                upsert=True,
            )
        else:
            collection.update_one(
                {"key": recent_key, "kind": "rate"},
                {"$inc": {"send_count": 1}},
            )
    else:
        collection.insert_one({
            "key": recent_key,
            "kind": "rate",
            "email": email,
            "purpose": purpose,
            "send_count": 1,
            "window_start": now,
            "expires_at": now + timedelta(hours=1),
        })

    code = f"{secrets.randbelow(1000000):06d}"
    expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)
    collection.delete_many({
        "email": email,
        "purpose": purpose,
        "kind": "otp",
    })
    collection.insert_one({
        "kind": "otp",
        "email": email,
        "purpose": purpose,
        "code_hash": _otp_hash(code),
        "attempts": 0,
        "created_at": now,
        "expires_at": expires_at,
    })

    subject = (
        "LIFEY - Mã xác minh email"
        if purpose == "verify_email"
        else "LIFEY - Mã đặt lại mật khẩu"
    )
    message = (
        f"Mã OTP LIFEY của bạn là: {code}\n"
        f"Mã có hiệu lực trong {settings.OTP_EXPIRE_MINUTES} phút."
    )
    try:
        send_mail(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [email],
            fail_silently=False,
        )
    except Exception:
        raise ValueError("Không thể gửi email OTP. Vui lòng kiểm tra cấu hình email.")


def verify_otp(email, code, purpose):
    email = email.strip().lower()
    now = utc_now()
    collection = otp_collection()
    otp = collection.find_one({
        "email": email,
        "purpose": purpose,
        "kind": "otp",
        "expires_at": {"$gt": now},
    })
    if not otp:
        raise ValueError("Mã OTP không hợp lệ hoặc đã hết hạn.")
    if otp["attempts"] >= 5:
        raise ValueError("Bạn đã nhập sai OTP quá nhiều lần.")
    if otp["code_hash"] != _otp_hash(str(code).strip()):
        collection.update_one({"_id": otp["_id"]}, {"$inc": {"attempts": 1}})
        raise ValueError("Mã OTP không chính xác.")
    collection.delete_many({
        "email": email,
        "purpose": purpose,
        "kind": "otp",
    })
    return True


def verify_email(email, code):
    verify_otp(email, code, "verify_email")
    user = users_collection().find_one_and_update(
        {"email": email.strip().lower()},
        {"$set": {
            "is_active": True,
            "is_verified": True,
            "verified_at": utc_now(),
            "updated_at": utc_now(),
        }},
        return_document=ReturnDocument.AFTER,
    )
    if not user:
        raise ValueError("Tài khoản không tồn tại.")
    return {
        "user": public_user(user),
        "tokens": create_tokens(user),
    }


def resend_verification(email):
    email = email.strip().lower()
    user = users_collection().find_one({"email": email})
    if not user:
        raise ValueError("Tài khoản không tồn tại.")
    if user.get("is_verified", False):
        raise ValueError("Email đã được xác minh.")
    send_otp(email, "verify_email")


def request_password_reset(email):
    email = email.strip().lower()
    user = users_collection().find_one({"email": email})
    if user and user.get("auth_provider") != "google":
        send_otp(email, "password_reset")


def reset_password(email, code, new_password):
    if len(new_password) < 8:
        raise ValueError("Mật khẩu phải có ít nhất 8 ký tự.")
    verify_otp(email, code, "password_reset")
    user = users_collection().find_one({
        "email": email.strip().lower(),
        "is_active": True,
    })
    if not user:
        raise ValueError("Tài khoản không tồn tại.")
    users_collection().update_one(
        {"_id": user["_id"]},
        {"$set": {
            "password": make_password(new_password),
            "updated_at": utc_now(),
        }},
    )
    revoke_all_sessions(str(user["_id"]))


def revoke_all_sessions(user_id):
    return sessions_collection().update_many(
        {"user_id": user_id, "revoked": False},
        {"$set": {"revoked": True, "revoked_at": utc_now()}},
    ).modified_count


def change_password(user_id, old_password, new_password):
    if len(new_password) < 8:
        raise ValueError("Mật khẩu mới phải có ít nhất 8 ký tự.")
    user = users_collection().find_one({"_id": ObjectId(user_id)})
    if not user:
        raise ValueError("Tài khoản không tồn tại.")
    if not check_password(old_password, user.get("password", "")):
        raise ValueError("Mật khẩu hiện tại không chính xác.")
    users_collection().update_one(
        {"_id": user["_id"]},
        {"$set": {
            "password": make_password(new_password),
            "updated_at": utc_now(),
        }},
    )
    revoke_all_sessions(str(user["_id"]))


def google_login(id_token_value):
    if not settings.GOOGLE_CLIENT_ID:
        raise ValueError("Google OAuth chưa được cấu hình.")
    try:
        claims = id_token.verify_oauth2_token(
            id_token_value,
            google_requests.Request(),
            settings.GOOGLE_CLIENT_ID,
        )
    except ValueError:
        raise ValueError("Google ID Token không hợp lệ.")
    if claims.get("iss") not in (
        "accounts.google.com",
        "https://accounts.google.com",
    ):
        raise ValueError("Issuer của Google ID Token không hợp lệ.")
    if not claims.get("email_verified"):
        raise ValueError("Email Google chưa được xác minh.")

    email = claims["email"].strip().lower()
    google_subject = claims["sub"]
    user = users_collection().find_one({
        "$or": [
            {"google_subject": google_subject},
            {"email": email},
        ]
    })
    now = utc_now()
    if user:
        users_collection().update_one(
            {"_id": user["_id"]},
            {"$set": {
                "google_subject": google_subject,
                "is_active": True,
                "is_verified": True,
                "auth_provider": "google",
                "updated_at": now,
            }},
        )
        user = users_collection().find_one({"_id": user["_id"]})
    else:
        user = {
            "email": email,
            "password": "",
            "full_name": claims.get("name") or email.split("@")[0],
            "google_subject": google_subject,
            "is_active": True,
            "is_verified": True,
            "auth_provider": "google",
            "created_at": now,
            "updated_at": now,
        }
        result = users_collection().insert_one(user)
        user["_id"] = result.inserted_id
    return {
        "user": public_user(user),
        "tokens": create_tokens(user),
    }


def decode_token(token, expected_type=None):
    payload = jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=["HS256"],
        options={
            "require": ["exp", "iat", "sub", "jti", "type"]
        },
    )

    if expected_type and payload.get("type") != expected_type:
        raise ValueError("Loại token không hợp lệ.")

    return payload


def get_user_from_access_token(token):
    payload = decode_token(token, "access")

    try:
        user_id = ObjectId(payload["sub"])
    except Exception:
        raise ValueError("Thông tin tài khoản trong token không hợp lệ.")

    user = users_collection().find_one({
        "_id": user_id,
        "is_active": True,
    })

    if not user:
        raise ValueError("Tài khoản không tồn tại hoặc đã bị khóa.")

    return user


def refresh_access_token(refresh_token):
    payload = decode_token(refresh_token, "refresh")

    session = sessions_collection().find_one_and_update(
        {
            "jti": payload["jti"],
            "user_id": payload["sub"],
            "revoked": False,
            "expires_at": {"$gt": utc_now()},
        },
        {
            "$set": {
                "revoked": True,
                "revoked_at": utc_now(),
            }
        },
    )

    if not session:
        raise ValueError("Refresh Token không hợp lệ hoặc đã được sử dụng.")

    user = users_collection().find_one({
        "_id": ObjectId(payload["sub"]),
        "is_active": True,
    })

    if not user:
        raise ValueError("Tài khoản không tồn tại hoặc đã bị khóa.")

    return {
        "user": public_user(user),
        "tokens": create_tokens(user),
    }


def revoke_refresh_token(refresh_token):
    payload = decode_token(refresh_token, "refresh")

    result = sessions_collection().update_one(
        {
            "jti": payload["jti"],
            "user_id": payload["sub"],
            "revoked": False,
        },
        {
            "$set": {
                "revoked": True,
                "revoked_at": utc_now(),
            }
        },
    )

    return result.modified_count > 0
