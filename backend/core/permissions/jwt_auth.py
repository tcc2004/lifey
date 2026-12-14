
from functools import wraps

from rest_framework.response import Response
from rest_framework import status

from core.services.auth_service import (
    get_user_from_access_token,
)


def jwt_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        authorization = request.headers.get(
            "Authorization", ""
        )

        parts = authorization.split()

        if len(parts) != 2 or parts[0].lower() != "bearer":
            return Response(
                {
                    "success": False,
                    "message": "Vui lòng cung cấp Access Token.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            user = get_user_from_access_token(parts[1])
            request.current_user = user

        except Exception:
            return Response(
                {
                    "success": False,
                    "message": "Access Token không hợp lệ hoặc đã hết hạn.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return view_func(request, *args, **kwargs)

    return wrapper
