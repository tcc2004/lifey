export type OrgRole =
  | "owner"
  | "company_admin"
  | "l1_director"
  | "l2_manager"
  | "l3_leader"
  | "employee";

export type MembershipStatus =
  | "pending"
  | "active"
  | "suspended"
  | "inactive"
  | "rejected";

export type InvitationStatus =
  | "pending"
  | "accepted"
  | "rejected"
  | "cancelled"
  | "expired";

export interface OrgMember {
  id: string;
  organization_id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: OrgRole;
  role_label: string;
  status: MembershipStatus;
  joined_at: string | null;
  left_at: string | null;
  left_reason: string | null;
  updated_at: string | null;
}

export interface OrgInvitation {
  id: string;
  organization_id: string;
  organization_name: string;
  email: string;
  role: OrgRole;
  role_label: string;
  status: InvitationStatus;
  invited_by: string | null;
  expires_at: string | null;
  responded_at: string | null;
  created_at: string | null;
  invite_token?: string;
  email_sent?: boolean;
  email_delivery_warning?: string;
}

export interface MembershipHistoryItem {
  id: string;
  organization_id: string;
  user_id: string;
  email: string;
  action: string;
  old_role: string | null;
  new_role: string | null;
  old_status: string | null;
  new_status: string | null;
  actor_id: string;
  note: string;
  created_at: string | null;
}

export interface RolePermissionEntry {
  key: OrgRole;
  label: string;
  level: number;
  permissions: string[];
}

export interface PermissionsResponse {
  success: boolean;
  current_role: OrgRole;
  current_role_label: string;
  current_permissions: string[];
  roles: RolePermissionEntry[];
}