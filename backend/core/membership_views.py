# core/membership_views.py
from pymongo import DESCENDING
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.mongo import get_mongo_database
from core.permissions.jwt_auth import jwt_required
from core.permissions.rbac import get_org_and_active_membership, require_org_permission
from core.services.membership_service import (
    cancel_invitation,
    change_member_role,
    get_permissions_catalog,
    invite_member_by_email,
    leave_organization,
    list_user_invitations,
    respond_to_invitation,
    serialize_history,
    serialize_invitation,
    serialize_membership,
    transfer_ownership,
    update_member_status,
)


@api_view(["GET"])
@jwt_required
@require_org_permission("members.view")
def org_members_list(request, organization_id):
    db = get_mongo_database()
    query = {"organization_id": request.org_id}

    role_filter = (request.query_params.get("role") or "").strip()
    status_filter = (request.query_params.get("status") or "").strip()
    search = (request.query_params.get("q") or "").strip().lower()

    if role_filter:
        query["role"] = role_filter
    if status_filter:
        query["status"] = status_filter

    items = list(db["memberships"].find(query).sort("created_at", DESCENDING))
    if search:
        items = [
            item
            for item in items
            if search in (item.get("user_email") or "").lower()
            or search in (item.get("user_full_name") or "").lower()
        ]

    return Response({
        "success": True,
        "members": [serialize_membership(item) for item in items],
    })


@api_view(["PATCH"])
@jwt_required
@require_org_permission("members.role.change")
def org_member_change_role(request, organization_id, user_id):
    db = get_mongo_database()
    new_role = (request.data.get("role") or "").strip()
    try:
        updated = change_member_role(
            db,
            org_id=request.org_id,
            actor_membership=request.membership,
            target_user_id=user_id,
            new_role=new_role,
        )
        return Response({
            "success": True,
            "message": "Cập nhật vai trò thành viên thành công.",
            "member": updated,
        })
    except (ValueError, PermissionError, LookupError) as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if isinstance(exc, PermissionError)
            else status.HTTP_404_NOT_FOUND
            if isinstance(exc, LookupError)
            else status.HTTP_400_BAD_REQUEST
        )
        return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["PATCH"])
@jwt_required
@require_org_permission("members.status.manage")
def org_member_change_status(request, organization_id, user_id):
    db = get_mongo_database()
    target_status = (request.data.get("status") or "").strip()
    reason = request.data.get("reason", "")
    try:
        updated = update_member_status(
            db,
            org_id=request.org_id,
            actor_membership=request.membership,
            target_user_id=user_id,
            target_status=target_status,
            reason=reason,
        )
        return Response({
            "success": True,
            "message": "Cập nhật trạng thái thành viên thành công.",
            "member": updated,
        })
    except (ValueError, PermissionError, LookupError) as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if isinstance(exc, PermissionError)
            else status.HTTP_404_NOT_FOUND
            if isinstance(exc, LookupError)
            else status.HTTP_400_BAD_REQUEST
        )
        return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["POST"])
@jwt_required
def org_leave(request, organization_id):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])
    reason = request.data.get("reason", "")
    try:
        org, membership = get_org_and_active_membership(db, organization_id, user_id)
        result = leave_organization(db, org=org, membership=membership, reason=reason)
        return Response({
            "success": True,
            "message": "Bạn đã rời khỏi công ty. Lịch sử làm việc và đóng góp vẫn được giữ lại.",
            **result,
        })
    except (ValueError, PermissionError, LookupError) as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if isinstance(exc, PermissionError)
            else status.HTTP_404_NOT_FOUND
            if isinstance(exc, LookupError)
            else status.HTTP_400_BAD_REQUEST
        )
        return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["POST"])
@jwt_required
@require_org_permission("ownership.transfer")
def org_transfer_ownership(request, organization_id):
    db = get_mongo_database()
    new_owner_id = (request.data.get("new_owner_user_id") or "").strip()
    if not new_owner_id:
        return Response(
            {"success": False, "message": "Vui lòng chọn thành viên nhận quyền Owner."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        result = transfer_ownership(
            db,
            org=request.org,
            current_owner_membership=request.membership,
            new_owner_user_id=new_owner_id,
        )
        return Response({
            "success": True,
            "message": "Chuyển quyền Owner thành công.",
            **result,
        })
    except (ValueError, PermissionError, LookupError) as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if isinstance(exc, PermissionError)
            else status.HTTP_404_NOT_FOUND
            if isinstance(exc, LookupError)
            else status.HTTP_400_BAD_REQUEST
        )
        return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["GET", "POST"])
@jwt_required
def org_invitations(request, organization_id):
    db = get_mongo_database()
    user_id = str(request.current_user["_id"])
    try:
        org, membership = get_org_and_active_membership(db, organization_id, user_id)
    except (ValueError, PermissionError, LookupError) as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if isinstance(exc, PermissionError)
            else status.HTTP_404_NOT_FOUND
            if isinstance(exc, LookupError)
            else status.HTTP_400_BAD_REQUEST
        )
        return Response({"success": False, "message": str(exc)}, status=code)

    if request.method == "GET":
        items = list(
            db["organization_invitations"]
            .find({"organization_id": org["_id"]})
            .sort("created_at", DESCENDING)
        )
        return Response({
            "success": True,
            "invitations": [serialize_invitation(item) for item in items],
        })

    email = request.data.get("email", "")
    role = request.data.get("role", "employee")
    expires_days = int(request.data.get("expires_days", 7) or 7)
    try:
        created = invite_member_by_email(
            db,
            org=org,
            actor_membership=membership,
            email=email,
            role=role,
            expires_days=expires_days,
        )
        return Response(
            {
                "success": True,
                "message": "Đã tạo lời mời thành viên.",
                "invitation": created,
            },
            status=status.HTTP_201_CREATED,
        )
    except (ValueError, PermissionError, LookupError) as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if isinstance(exc, PermissionError)
            else status.HTTP_404_NOT_FOUND
            if isinstance(exc, LookupError)
            else status.HTTP_400_BAD_REQUEST
        )
        return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["POST"])
@jwt_required
@require_org_permission("members.invite")
def org_invitation_cancel(request, organization_id, invitation_id):
    db = get_mongo_database()
    actor_id = str(request.current_user["_id"])
    try:
        cancel_invitation(
            db,
            org_id=request.org_id,
            invitation_id=invitation_id,
            actor_id=actor_id,
        )
        return Response({"success": True, "message": "Đã hủy lời mời."})
    except (ValueError, LookupError) as exc:
        code = status.HTTP_404_NOT_FOUND if isinstance(exc, LookupError) else status.HTTP_400_BAD_REQUEST
        return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["GET"])
@jwt_required
def my_invitations(request):
    db = get_mongo_database()
    items = list_user_invitations(db, request.current_user)
    return Response({"success": True, "invitations": items})


@api_view(["POST"])
@jwt_required
def invitation_accept(request, invitation_id):
    db = get_mongo_database()
    try:
        result = respond_to_invitation(
            db, invitation_id=invitation_id, user=request.current_user, accept=True
        )
        return Response({
            "success": True,
            "message": "Chấp nhận lời mời thành công.",
            **result,
        })
    except (ValueError, PermissionError, LookupError) as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if isinstance(exc, PermissionError)
            else status.HTTP_404_NOT_FOUND
            if isinstance(exc, LookupError)
            else status.HTTP_400_BAD_REQUEST
        )
        return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["POST"])
@jwt_required
def invitation_reject(request, invitation_id):
    db = get_mongo_database()
    try:
        result = respond_to_invitation(
            db, invitation_id=invitation_id, user=request.current_user, accept=False
        )
        return Response({
            "success": True,
            "message": "Đã từ chối lời mời.",
            **result,
        })
    except (ValueError, PermissionError, LookupError) as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if isinstance(exc, PermissionError)
            else status.HTTP_404_NOT_FOUND
            if isinstance(exc, LookupError)
            else status.HTTP_400_BAD_REQUEST
        )
        return Response({"success": False, "message": str(exc)}, status=code)


@api_view(["GET"])
@jwt_required
@require_org_permission("history.view")
def org_membership_history(request, organization_id):
    db = get_mongo_database()
    rows = list(
        db["membership_history"]
        .find({"organization_id": request.org_id})
        .sort("created_at", DESCENDING)
        .limit(100)
    )
    return Response({
        "success": True,
        "history": [serialize_history(row) for row in rows],
    })


@api_view(["GET"])
@jwt_required
@require_org_permission("workspace.view")
def org_permissions_info(request, organization_id):
    role = request.membership.get("role", "employee")
    return Response({
        "success": True,
        **get_permissions_catalog(role),
    })