
from django.urls import path
from .services.organization_service import organizations
from . import views
from . import auth_views
from . import workspace_views
from .services import profile_views
from . import company_workspace_views
from . import membership_views
from . import employee_permission_views
from . import attendance_views
from . import leave_views
from . import bird_views
from . import gamification_views


urlpatterns = [
    # Health check
    path("health/", views.health_check, name="health-check"),

    # Authentication
    path("auth/register/", auth_views.register, name="auth-register"),
    path("auth/login/", auth_views.login, name="auth-login"),
    path("auth/refresh/", auth_views.refresh, name="auth-refresh"),
    path("auth/logout/", auth_views.logout, name="auth-logout"),
    path("auth/me/", auth_views.me, name="auth-me"),
    path("auth/google/", auth_views.google_login_view, name="auth-google"),
    path("auth/verify-email/", auth_views.verify_email_otp, name="auth-verify-email"),
    path("auth/resend-otp/", auth_views.resend_email_otp, name="auth-resend-otp"),
    path("auth/forgot-password/", auth_views.forgot_password, name="auth-forgot-password"),
    path("auth/reset-password/", auth_views.reset_password_view, name="auth-reset-password"),
    path("auth/change-password/", auth_views.change_password_view, name="auth-change-password"),



# Thêm vào urlpatterns trong core/urls.py:
    path("organizations/<str:organization_id>/attendance/schedules/", attendance_views.attendance_schedules, name="attendance-schedules"),
    path("organizations/<str:organization_id>/attendance/schedules/<str:schedule_id>/", attendance_views.attendance_schedule_detail, name="attendance-schedule-detail"),
    path("organizations/<str:organization_id>/attendance/assignments/", attendance_views.attendance_assignments, name="attendance-assignments"),
    path("organizations/<str:organization_id>/attendance/holidays/", attendance_views.attendance_holidays, name="attendance-holidays"),
    path("organizations/<str:organization_id>/attendance/holidays/<str:holiday_id>/", attendance_views.attendance_holiday_detail, name="attendance-holiday-detail"),
    path("organizations/<str:organization_id>/attendance/shift-swaps/", attendance_views.attendance_shift_swaps, name="attendance-shift-swaps"),
    path("organizations/<str:organization_id>/attendance/shift-swaps/<str:swap_id>/review/", attendance_views.attendance_shift_swap_review, name="attendance-shift-swap-review"),
    path("organizations/<str:organization_id>/attendance/check-in/", attendance_views.attendance_check_in, name="attendance-check-in"),
    path("organizations/<str:organization_id>/attendance/check-out/", attendance_views.attendance_check_out, name="attendance-check-out"),
    path("organizations/<str:organization_id>/attendance/records/", attendance_views.attendance_records_list, name="attendance-records"),
    path("organizations/<str:organization_id>/attendance/calendar/", attendance_views.attendance_calendar, name="attendance-calendar"),
    path("organizations/<str:organization_id>/attendance/statistics/", attendance_views.attendance_statistics, name="attendance-statistics"),
    path("organizations/<str:organization_id>/attendance/timesheet/", attendance_views.attendance_timesheet, name="attendance-timesheet"),
    path("organizations/<str:organization_id>/attendance/timesheet/lock/", attendance_views.attendance_timesheet_lock, name="attendance-timesheet-lock"),
    path("organizations/<str:organization_id>/attendance/corrections/", attendance_views.attendance_corrections, name="attendance-corrections"),
    path("organizations/<str:organization_id>/attendance/corrections/<str:correction_id>/review/", attendance_views.attendance_correction_review, name="attendance-correction-review"),
    path("organizations/<str:organization_id>/attendance/export/", attendance_views.attendance_export, name="attendance-export"),

    # Leave management
    path("organizations/<str:organization_id>/leave/types/", leave_views.leave_types, name="leave-types"),
    path("organizations/<str:organization_id>/leave/requests/", leave_views.leave_requests, name="leave-requests"),
    path("organizations/<str:organization_id>/leave/requests/<str:request_id>/review/", leave_views.leave_request_review, name="leave-request-review"),
    path("organizations/<str:organization_id>/leave/requests/<str:request_id>/cancel/", leave_views.leave_request_cancel, name="leave-request-cancel"),
    path("organizations/<str:organization_id>/gamification/company-bird/", gamification_views.company_bird, name="company-bird"),

    # Profile
    path("profile/", profile_views.profile_detail, name="profile-detail"),
    path("profile/update/", profile_views.update_profile, name="profile-update"),
    path("profile/avatar/", profile_views.avatar_update, name="profile-avatar"),
    path("workspaces/personal/bird/", bird_views.personal_bird, name="personal-bird"),
    path("workspaces/personal/bird/interact/", bird_views.personal_bird_interaction, name="personal-bird-interact"),
    path("workspaces/personal/bird/update/", bird_views.personal_bird_update, name="personal-bird-update"),
    path("gamification/state/", gamification_views.gamification_state, name="gamification-state"),
    path("gamification/missions/<str:mission_id>/claim/", gamification_views.claim_mission, name="gamification-mission-claim"),
    path("notifications/", gamification_views.notifications, name="notifications"),
    path("dashboard/personal/", gamification_views.personal_dashboard, name="personal-dashboard"),
    path("ai/assistant/", gamification_views.ai_assistant, name="ai-assistant"),

    # Personal Workspace
    path(
        "workspaces/personal/",
        workspace_views.personal_workspace_detail,
        name="personal-workspace",
    ),

    # Organizations
    path("organizations/", organizations, name="organizations"),
    path(
        "organizations/<str:organization_id>/workspace/",
        company_workspace_views.company_workspace_detail,
        name="company-workspace-detail",
    ),
    # Memberships
    path("invitations/my/", membership_views.my_invitations, name="my-invitations"),
    path("invitations/<str:invitation_id>/accept/", membership_views.invitation_accept, name="invitation-accept"),
    path("invitations/<str:invitation_id>/reject/", membership_views.invitation_reject, name="invitation-reject"),

    path("organizations/<str:organization_id>/members/", membership_views.org_members_list, name="org-members"),
    path("organizations/<str:organization_id>/members/<str:user_id>/role/", membership_views.org_member_change_role, name="org-member-role"),
    path("organizations/<str:organization_id>/members/<str:user_id>/status/", membership_views.org_member_change_status, name="org-member-status"),
    path("organizations/<str:organization_id>/leave/", membership_views.org_leave, name="org-leave"),
    path("organizations/<str:organization_id>/transfer-ownership/", membership_views.org_transfer_ownership, name="org-transfer-ownership"),
    path("organizations/<str:organization_id>/invitations/", membership_views.org_invitations, name="org-invitations"),
    path("organizations/<str:organization_id>/invitations/<str:invitation_id>/cancel/", membership_views.org_invitation_cancel, name="org-invitation-cancel"),
    path("organizations/<str:organization_id>/membership-history/", membership_views.org_membership_history, name="org-membership-history"),
    path("organizations/<str:organization_id>/permissions/", membership_views.org_permissions_info, name="org-permissions"),


# Thêm vào urlpatterns trong core/urls.py:
path("organizations/<str:organization_id>/departments/", employee_permission_views.org_departments, name="org-departments"),
path("organizations/<str:organization_id>/departments/<str:department_id>/", employee_permission_views.org_department_detail, name="org-department-detail"),
path("organizations/<str:organization_id>/positions/", employee_permission_views.org_positions, name="org-positions"),
path("organizations/<str:organization_id>/positions/<str:position_id>/", employee_permission_views.org_position_detail, name="org-position-detail"),
path("organizations/<str:organization_id>/employees/", employee_permission_views.org_employees_list, name="org-employees"),
path("organizations/<str:organization_id>/employees/<str:user_id>/", employee_permission_views.org_employee_detail, name="org-employee-detail"),
path("organizations/<str:organization_id>/rbac-matrix/", employee_permission_views.org_rbac_matrix, name="org-rbac-matrix"),
path("organizations/<str:organization_id>/permission-audits/", employee_permission_views.org_permission_audits, name="org-permission-audits"),


















]
