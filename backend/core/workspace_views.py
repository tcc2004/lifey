
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.permissions.jwt_auth import jwt_required
from core.services.workspace_service import (
    get_or_create_personal_workspace,
    serialize_personal_workspace,
)


@api_view(["GET"])
@jwt_required
def personal_workspace_detail(request):
    user = request.current_user

    workspace = get_or_create_personal_workspace(
        str(user["_id"])
    )

    return Response({
        "success": True,
        "workspace": serialize_personal_workspace(workspace),
    })
