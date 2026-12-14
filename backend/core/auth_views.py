
import jwt

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.services.auth_service import (
    ensure_auth_indexes,
    register_user,
    login_user,
    refresh_access_token,
    revoke_refresh_token,
    public_user,
    verify_email,
    resend_verification,
    request_password_reset,
    reset_password,
    change_password,
    google_login,
)

from core.permissions.jwt_auth import jwt_required


@api_view(["POST"])
def register(request):
    try:
        ensure_auth_indexes()
    except RuntimeError as error:
        return Response(
            {"success": False, "message": str(error)},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    email = request.data.get("email", "")
    password = request.data.get("password", "")
    full_name = request.data.get("full_name", "")

    if not all([email, password, full_name]):
        return Response(
            {
                "success": False,
                "message": "Vui lòng nhập đầy đủ thông tin.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        result = register_user(
            email,
            password,
            full_name,
        )

        return Response(
            {
                "success": True,
                "message": "Đăng ký tài khoản thành công.",
                **result,
            },
            status=status.HTTP_201_CREATED,
        )

    except ValueError as error:
        return Response(
            {
                "success": False,
                "message": str(error),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


@api_view(["POST"])
def login(request):
    try:
        ensure_auth_indexes()
    except RuntimeError as error:
        return Response(
            {"success": False, "message": str(error)},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    email = request.data.get("email", "")
    password = request.data.get("password", "")

    if not email or not password:
        return Response(
            {
                "success": False,
                "message": "Vui lòng nhập email và mật khẩu.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        result = login_user(email, password)

        return Response({
            "success": True,
            "message": "Đăng nhập thành công.",
            **result,
        })

    except ValueError as error:
        return Response(
            {
                "success": False,
                "message": str(error),
            },
            status=status.HTTP_401_UNAUTHORIZED,
        )


@api_view(["POST"])
def refresh(request):
    refresh_token = request.data.get("refresh", "")

    if not refresh_token:
        return Response(
            {
                "success": False,
                "message": "Refresh Token không được để trống.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        result = refresh_access_token(refresh_token)

        return Response({
            "success": True,
            "message": "Làm mới token thành công.",
            **result,
        })

    except (ValueError, jwt.InvalidTokenError):
        return Response(
            {
                "success": False,
                "message": "Refresh Token không hợp lệ hoặc đã hết hạn.",
            },
            status=status.HTTP_401_UNAUTHORIZED,
        )


@api_view(["POST"])
def logout(request):
    refresh_token = request.data.get("refresh", "")

    if not refresh_token:
        return Response(
            {
                "success": False,
                "message": "Refresh Token không được để trống.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        revoked = revoke_refresh_token(refresh_token)

        return Response({
            "success": True,
            "message": (
                "Đăng xuất thành công."
                if revoked
                else "Phiên đăng nhập đã được thu hồi hoặc không còn hiệu lực."
            ),
        })

    except (ValueError, jwt.InvalidTokenError):
        return Response(
            {
                "success": False,
                "message": "Refresh Token không hợp lệ.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


@api_view(["GET"])
@jwt_required
def me(request):
    return Response({
        "success": True,
        "user": public_user(request.current_user),
    })


@api_view(["POST"])
def verify_email_otp(request):
    email = request.data.get("email", "")
    code = request.data.get("otp", "")
    if not email or not code:
        return Response({"success": False, "message": "Vui lòng nhập email và mã OTP."}, status=400)
    try:
        result = verify_email(email, code)
        return Response({"success": True, "message": "Xác minh email thành công.", **result})
    except ValueError as error:
        return Response({"success": False, "message": str(error)}, status=400)


@api_view(["POST"])
def resend_email_otp(request):
    email = request.data.get("email", "")
    if not email:
        return Response({"success": False, "message": "Email không được để trống."}, status=400)
    try:
        resend_verification(email)
        return Response({"success": True, "message": "Đã gửi lại mã OTP."})
    except ValueError as error:
        return Response({"success": False, "message": str(error)}, status=400)


@api_view(["POST"])
def forgot_password(request):
    email = request.data.get("email", "")
    if not email:
        return Response({"success": False, "message": "Email không được để trống."}, status=400)
    try:
        request_password_reset(email)
    except ValueError as error:
        return Response({"success": False, "message": str(error)}, status=400)
    return Response({
        "success": True,
        "message": "Nếu email tồn tại, mã OTP đặt lại mật khẩu đã được gửi.",
    })


@api_view(["POST"])
def reset_password_view(request):
    email = request.data.get("email", "")
    code = request.data.get("otp", "")
    new_password = request.data.get("new_password", "")
    if not all([email, code, new_password]):
        return Response({"success": False, "message": "Vui lòng nhập đầy đủ thông tin."}, status=400)
    try:
        reset_password(email, code, new_password)
        return Response({"success": True, "message": "Đặt lại mật khẩu thành công."})
    except ValueError as error:
        return Response({"success": False, "message": str(error)}, status=400)


@api_view(["POST"])
@jwt_required
def change_password_view(request):
    old_password = request.data.get("old_password", "")
    new_password = request.data.get("new_password", "")
    if not old_password or not new_password:
        return Response({"success": False, "message": "Vui lòng nhập đầy đủ mật khẩu."}, status=400)
    try:
        change_password(str(request.current_user["_id"]), old_password, new_password)
        return Response({"success": True, "message": "Đổi mật khẩu thành công. Vui lòng đăng nhập lại."})
    except ValueError as error:
        return Response({"success": False, "message": str(error)}, status=400)


@api_view(["POST"])
def google_login_view(request):
    credential = request.data.get("credential", "")
    if not credential:
        return Response({"success": False, "message": "Google credential không được để trống."}, status=400)
    try:
        result = google_login(credential)
        return Response({"success": True, "message": "Đăng nhập Google thành công.", **result})
    except ValueError as error:
        return Response({"success": False, "message": str(error)}, status=401)
