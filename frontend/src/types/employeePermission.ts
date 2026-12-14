import type { OrgRole } from "./membership";

export interface DepartmentItem {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  description: string;
  manager_user_id: string | null;
  status: "active" | "inactive";
}

export interface PositionItem {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  level_hint: OrgRole | null;
  description: string;
  status: "active" | "inactive";
}

export type EmploymentType = "full_time" | "part_time" | "intern" | "contract";
export type EmployeeWorkStatus = "working" | "on_leave" | "suspended" | "resigned";

export interface EmployeeRecord {
  user_id: string;
  membership_id: string;
  email: string;
  full_name: string;
  role: OrgRole;
  role_label: string;
  membership_status: string;
  employee_code: string;
  department_id: string | null;
  department_name: string | null;
  position_id: string | null;
  position_name: string | null;
  manager_user_id: string | null;
  team_member_ids: string[];
  scope_department_ids: string[];
  employment_type: EmploymentType;
  work_status: EmployeeWorkStatus;
  hire_date: string | null;
  notes: string;
}

export interface RolePolicyRow {
  role: OrgRole;
  role_label: string;
  level: number;
  permissions: string[];
  default_permissions: string[];
}

export interface RbacMatrixResponse {
  success: boolean;
  current_role: OrgRole;
  current_role_label: string;
  current_permissions: string[];
  all_permissions: string[];
  roles: RolePolicyRow[];
}

export interface PermissionAuditItem {
  id: string;
  organization_id: string;
  target_user_id: string;
  target_role: string | null;
  action: string;
  before: Record<string, unknown>;
  after: Record<string, unknown>;
  actor_id: string;
  created_at: string | null;
}