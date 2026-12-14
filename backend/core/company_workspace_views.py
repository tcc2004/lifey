
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from core.permissions.jwt_auth import jwt_required

from core.services.company_workspace_service import (
    get_company_workspace,
    update_company_workspace,
    serialize_workspace,
)


@api_view(["GET", "PATCH"])
@jwt_required
def company_workspace_detail(request, organization_id):
    user_id = str(request.current_user["_id"])

    try:
        if request.method == "GET":
            workspace, membership = get_company_workspace(
                organization_id,
                user_id,
            )

            return Response({
                "success": True,
                "workspace": serialize_workspace(workspace),
                "membership": {
                    "role": membership.get("role"),
                    "status": membership.get("status"),
                },
                "can_manage": membership.get("role") == "owner",
            }, status=status.HTTP_200_OK)

        workspace = update_company_workspace(
            organization_id,
            user_id,
            request.data,
        )

        return Response({
            "success": True,
            "message": "Cập nhật Company Workspace thành công.",
            "workspace": serialize_workspace(workspace),
        }, status=status.HTTP_200_OK)

    except ValueError as exc:
        return Response({
            "success": False,
            "message": str(exc),
        }, status=status.HTTP_400_BAD_REQUEST)

    except PermissionError as exc:
        return Response({
            "success": False,
            "message": str(exc),
        }, status=status.HTTP_403_FORBIDDEN)

    except LookupError as exc:
        return Response({
            "success": False,
            "message": str(exc),
        }, status=status.HTTP_404_NOT_FOUND)
