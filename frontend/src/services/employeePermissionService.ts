import api from "./api";
import type {
  DepartmentItem,
  EmployeeRecord,
  EmployeeWorkStatus,
  EmploymentType,
  PermissionAuditItem,
  PositionItem,
  RbacMatrixResponse,
} from "../types/employeePermission";
import type { OrgRole } from "../types/membership";

export const employeePermissionService = {
  async getDepartments(orgId: string): Promise<DepartmentItem[]> {
    const res = await api.get(`/organizations/${orgId}/departments/`);
    return res.data.departments || [];
  },

  async createDepartment(
    orgId: string,
    payload: { code: string; name: string; description?: string; manager_user_id?: string | null }
  ): Promise<DepartmentItem> {
    const res = await api.post(`/organizations/${orgId}/departments/`, payload);
    return res.data.department;
  },

  async updateDepartment(
    orgId: string,
    deptId: string,
    payload: Partial<{ code: string; name: string; description: string; manager_user_id: string | null; status: "active" | "inactive" }>
  ): Promise<DepartmentItem> {
    const res = await api.patch(`/organizations/${orgId}/departments/${deptId}/`, payload);
    return res.data.department;
  },

  async getPositions(orgId: string): Promise<PositionItem[]> {
    const res = await api.get(`/organizations/${orgId}/positions/`);
    return res.data.positions || [];
  },

  async createPosition(
    orgId: string,
    payload: { code: string; name: string; level_hint?: OrgRole | ""; description?: string }
  ): Promise<PositionItem> {
    const res = await api.post(`/organizations/${orgId}/positions/`, payload);
    return res.data.position;
  },

  async updatePosition(
    orgId: string,
    posId: string,
    payload: Partial<{ name: string; level_hint: OrgRole | null; description: string; status: "active" | "inactive" }>
  ): Promise<PositionItem> {
    const res = await api.patch(`/organizations/${orgId}/positions/${posId}/`, payload);
    return res.data.position;
  },

  async getEmployees(
    orgId: string,
    params?: { department_id?: string; position_id?: string; role?: string; work_status?: string; q?: string }
  ): Promise<EmployeeRecord[]> {
    const res = await api.get(`/organizations/${orgId}/employees/`, { params });
    return res.data.employees || [];
  },

  async getEmployeeDetail(orgId: string, userId: string): Promise<EmployeeRecord> {
    const res = await api.get(`/organizations/${orgId}/employees/${userId}/`);
    return res.data.employee;
  },

  async updateEmployee(
    orgId: string,
    userId: string,
    payload: Partial<{
      employee_code: string;
      department_id: string | null;
      position_id: string | null;
      manager_user_id: string | null;
      team_member_ids: string[];
      scope_department_ids: string[];
      employment_type: EmploymentType;
      work_status: EmployeeWorkStatus;
      hire_date: string | null;
      notes: string;
    }>
  ): Promise<EmployeeRecord> {
    const res = await api.patch(`/organizations/${orgId}/employees/${userId}/`, payload);
    return res.data.employee;
  },

  async getRbacMatrix(orgId: string): Promise<RbacMatrixResponse> {
    const res = await api.get(`/organizations/${orgId}/rbac-matrix/`);
    return res.data;
  },

  async updateRolePermissions(
    orgId: string,
    role: OrgRole,
    permissions: string[]
  ): Promise<void> {
    await api.put(`/organizations/${orgId}/rbac-matrix/`, { role, permissions });
  },

  async getPermissionAudits(orgId: string): Promise<PermissionAuditItem[]> {
    const res = await api.get(`/organizations/${orgId}/permission-audits/`);
    return res.data.audits || [];
  },
};