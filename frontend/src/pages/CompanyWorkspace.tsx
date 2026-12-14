import "./CompanyWorkspace.css";
import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { useAuth } from "../context/AuthContext";
import companyWorkspaceService from "../services/companyWorkspaceService";
import { membershipService } from "../services/membershipService";
import { employeePermissionService } from "../services/employeePermissionService";
import type { CompanyWorkspace } from "../types/companyWorkspace";
import type {
  MembershipHistoryItem,
  OrgInvitation,
  OrgMember,
  OrgRole,
  PermissionsResponse,
} from "../types/membership";
import type {
  DepartmentItem,
  EmployeeRecord,
  EmployeeWorkStatus,
  PermissionAuditItem,
  PositionItem,
  RbacMatrixResponse,
} from "../types/employeePermission";

const ASSIGNABLE_ROLES: Array<{ value: OrgRole; label: string }> = [
  { value: "company_admin", label: "Company Admin" },
  { value: "l1_director", label: "L1 – Director" },
  { value: "l2_manager", label: "L2 – Manager" },
  { value: "l3_leader", label: "L3 – Leader" },
  { value: "employee", label: "Employee" },
];

export default function CompanyWorkspacePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [workspace, setWorkspace] = useState<CompanyWorkspace | null>(null);
  const [role, setRole] = useState<string>("employee");
  const [permissionsData, setPermissionsData] = useState<PermissionsResponse | null>(null);

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [logoUrl, setLogoUrl] = useState("");

  const [members, setMembers] = useState<OrgMember[]>([]);
  const [invitations, setInvitations] = useState<OrgInvitation[]>([]);
  const [history, setHistory] = useState<MembershipHistoryItem[]>([]);

  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [positions, setPositions] = useState<PositionItem[]>([]);
  const [employees, setEmployees] = useState<EmployeeRecord[]>([]);
  const [selectedEmployee, setSelectedEmployee] = useState<EmployeeRecord | null>(null);
  const [rbacMatrix, setRbacMatrix] = useState<RbacMatrixResponse | null>(null);
  const [audits, setAudits] = useState<PermissionAuditItem[]>([]);

  const [deptCode, setDeptCode] = useState("");
  const [deptName, setDeptName] = useState("");
  const [posCode, setPosCode] = useState("");
  const [posName, setPosName] = useState("");
  const [posLevelHint, setPosLevelHint] = useState<OrgRole | "">("employee");

  const [empDeptId, setEmpDeptId] = useState("");
  const [empPosId, setEmpPosId] = useState("");
  const [empWorkStatus, setEmpWorkStatus] = useState<EmployeeWorkStatus>("working");
  const [empScopeDeptIds, setEmpScopeDeptIds] = useState<string[]>([]);
  const [empTeamIds, setEmpTeamIds] = useState<string[]>([]);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<OrgRole>("employee");
  const [newOwnerId, setNewOwnerId] = useState("");
  const [leaveReason, setLeaveReason] = useState("");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [managementTab, setManagementTab] = useState<
    "overview" | "members" | "people" | "rbac"
  >("overview");

  const isOwner = role === "owner";
  const canManageWorkspace =
    permissionsData?.current_permissions.includes("workspace.update") || isOwner;
  const canInvite =
    permissionsData?.current_permissions.includes("members.invite") || isOwner;
  const canChangeRole =
    permissionsData?.current_permissions.includes("members.role.change") || isOwner;
  const canChangeStatus =
    permissionsData?.current_permissions.includes("members.status.manage") || isOwner;
  const canViewHistory =
    permissionsData?.current_permissions.includes("history.view") || isOwner;

  async function loadStage4Data(orgId: string, perms: string[]) {
    const [depts, posList, empList, matrix, auditList] = await Promise.all([
      perms.includes("departments.view")
        ? employeePermissionService.getDepartments(orgId).catch(() => [])
        : Promise.resolve([]),
      perms.includes("positions.view")
        ? employeePermissionService.getPositions(orgId).catch(() => [])
        : Promise.resolve([]),
      perms.includes("employees.view")
        ? employeePermissionService.getEmployees(orgId).catch(() => [])
        : Promise.resolve([]),
      perms.includes("roles.view")
        ? employeePermissionService.getRbacMatrix(orgId).catch(() => null)
        : Promise.resolve(null),
      perms.includes("audits.view")
        ? employeePermissionService.getPermissionAudits(orgId).catch(() => [])
        : Promise.resolve([]),
    ]);
    setDepartments(depts);
    setPositions(posList);
    setEmployees(empList);
    setRbacMatrix(matrix);
    setAudits(auditList);
  }

  function openEmployeeDetail(emp: EmployeeRecord) {
    setSelectedEmployee(emp);
    setEmpDeptId(emp.department_id || "");
    setEmpPosId(emp.position_id || "");
    setEmpWorkStatus(emp.work_status);
    setEmpScopeDeptIds(emp.scope_department_ids || []);
    setEmpTeamIds(emp.team_member_ids || []);
  }

  async function handleSaveEmployeeDetail(event: FormEvent) {
    event.preventDefault();
    if (!id || !selectedEmployee) return;
    setError("");
    setMessage("");
    try {
      const updated = await employeePermissionService.updateEmployee(
        id,
        selectedEmployee.user_id,
        {
          department_id: empDeptId || null,
          position_id: empPosId || null,
          work_status: empWorkStatus,
          scope_department_ids: empScopeDeptIds,
          team_member_ids: empTeamIds,
        }
      );
      setSelectedEmployee(updated);
      setMessage("Đã cập nhật hồ sơ, phòng ban, chức vụ và phạm vi dữ liệu.");
      await loadStage4Data(id, rbacMatrix?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Cập nhật hồ sơ nhân viên thất bại.");
    }
  }

  async function handleCreateDepartment(event: FormEvent) {
    event.preventDefault();
    if (!id) return;
    setError("");
    setMessage("");
    try {
      await employeePermissionService.createDepartment(id, {
        code: deptCode,
        name: deptName,
      });
      setDeptCode("");
      setDeptName("");
      setMessage("Đã tạo phòng ban.");
      await loadStage4Data(id, permissionsData?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể tạo phòng ban.");
    }
  }

  async function handleToggleDepartment(dept: DepartmentItem) {
    if (!id) return;
    setError("");
    setMessage("");
    try {
      await employeePermissionService.updateDepartment(id, dept.id, {
        status: dept.status === "active" ? "inactive" : "active",
      });
      setMessage("Đã cập nhật trạng thái phòng ban.");
      await loadStage4Data(id, permissionsData?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể cập nhật phòng ban.");
    }
  }

  async function handleCreatePosition(event: FormEvent) {
    event.preventDefault();
    if (!id) return;
    setError("");
    setMessage("");
    try {
      await employeePermissionService.createPosition(id, {
        code: posCode,
        name: posName,
        level_hint: posLevelHint,
      });
      setPosCode("");
      setPosName("");
      setPosLevelHint("employee");
      setMessage("Đã tạo chức vụ.");
      await loadStage4Data(id, permissionsData?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể tạo chức vụ.");
    }
  }

  async function handleTogglePosition(position: PositionItem) {
    if (!id) return;
    setError("");
    setMessage("");
    try {
      await employeePermissionService.updatePosition(id, position.id, {
        status: position.status === "active" ? "inactive" : "active",
      });
      setMessage("Đã cập nhật trạng thái chức vụ.");
      await loadStage4Data(id, permissionsData?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể cập nhật chức vụ.");
    }
  }

  async function handleToggleRolePermission(
    roleKey: OrgRole,
    currentPerms: string[],
    perm: string
  ) {
    if (!id) return;
    const next = currentPerms.includes(perm)
      ? currentPerms.filter((item) => item !== perm)
      : [...currentPerms, perm];
    setError("");
    setMessage("");
    try {
      await employeePermissionService.updateRolePermissions(id, roleKey, next);
      setMessage(`Đã lưu quyền hạn cho vai trò ${roleKey}.`);
      await loadStage4Data(id, rbacMatrix?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể cập nhật quyền hạn.");
    }
  }

  async function reloadOrgDetails(orgId: string, perms: string[]) {
    const [memList, histList, invList] = await Promise.all([
      membershipService.getMembers(orgId).catch(() => []),
      perms.includes("history.view")
        ? membershipService.getHistory(orgId).catch(() => [])
        : Promise.resolve([]),
      perms.includes("members.invite")
        ? membershipService.getOrgInvitations(orgId).catch(() => [])
        : Promise.resolve([]),
    ]);
    setMembers(memList);
    setHistory(histList);
    setInvitations(invList);
    const candidate = memList.find(
      (m) => m.status === "active" && m.user_id !== user?.id
    );
    setNewOwnerId(candidate ? candidate.user_id : "");
  }

  useEffect(() => {
    if (!id) return;
    let active = true;

    async function loadAll() {
      try {
        setLoading(true);
        setError("");

        const [wsResult, permsResult] = await Promise.all([
          companyWorkspaceService.getWorkspace(id!),
          membershipService.getPermissions(id!),
        ]);

        if (!active) return;

        setWorkspace(wsResult.workspace);
        setRole(wsResult.membership.role);
        setPermissionsData(permsResult);
        setName(wsResult.workspace.name);
        setDescription(wsResult.workspace.description);
        setLogoUrl(wsResult.workspace.logo_url);

        await Promise.all([
          reloadOrgDetails(id!, permsResult.current_permissions || []),
          loadStage4Data(id!, permsResult.current_permissions || []),
        ]);
      } catch (err: any) {
        if (!active) return;
        setError(
          err.response?.data?.message || "Không thể tải Company Workspace."
        );
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadAll();
    return () => {
      active = false;
    };
  }, [id, user?.id]);

  async function handleSubmitWorkspace(event: FormEvent) {
    event.preventDefault();
    if (!id || !canManageWorkspace) return;
    try {
      setSaving(true);
      setError("");
      setMessage("");
      const updated = await companyWorkspaceService.updateWorkspace(id, {
        name,
        description,
        logo_url: logoUrl,
      });
      setWorkspace(updated);
      setMessage("Cập nhật Workspace thành công.");
    } catch (err: any) {
      setError(err.response?.data?.message || "Cập nhật Workspace thất bại.");
    } finally {
      setSaving(false);
    }
  }

  async function handleInvite(event: FormEvent) {
    event.preventDefault();
    if (!id || !canInvite) return;
    setError("");
    setMessage("");
    try {
      const created = await membershipService.sendInvitation(id, {
        email: inviteEmail,
        role: inviteRole,
      });
      setInviteEmail("");
      setMessage(
        created.email_sent
          ? "Đã lưu lời mời và gửi email thông báo."
          : "Đã lưu lời mời. Người được mời có thể mở mục Tổ chức để chấp nhận."
      );
      await reloadOrgDetails(id, permissionsData?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể gửi lời mời.");
    }
  }

  async function handleCancelInvitation(invitationId: string) {
    if (!id) return;
    setError("");
    setMessage("");
    try {
      await membershipService.cancelInvitation(id, invitationId);
      setMessage("Đã hủy lời mời.");
      await reloadOrgDetails(id, permissionsData?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể hủy lời mời.");
    }
  }

  async function handleRoleChange(memberUserId: string, nextRole: OrgRole) {
    if (!id) return;
    setError("");
    setMessage("");
    try {
      await membershipService.changeMemberRole(id, memberUserId, nextRole);
      setMessage("Đã cập nhật vai trò thành viên.");
      await reloadOrgDetails(id, permissionsData?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể đổi vai trò.");
    }
  }

  async function handleStatusToggle(member: OrgMember) {
    if (!id) return;
    const nextStatus = member.status === "suspended" ? "active" : "suspended";
    setError("");
    setMessage("");
    try {
      await membershipService.changeMemberStatus(id, member.user_id, nextStatus);
      setMessage(
        nextStatus === "suspended"
          ? "Đã khóa thành viên."
          : "Đã mở khóa thành viên."
      );
      await reloadOrgDetails(id, permissionsData?.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể cập nhật trạng thái.");
    }
  }

  async function handleTransferOwnership(event: FormEvent) {
    event.preventDefault();
    if (!id || !newOwnerId) return;
    setError("");
    setMessage("");
    try {
      const msg = await membershipService.transferOwnership(id, newOwnerId);
      setMessage(msg);
      const perms = await membershipService.getPermissions(id);
      setRole(perms.current_role);
      setPermissionsData(perms);
      await reloadOrgDetails(id, perms.current_permissions || []);
    } catch (err: any) {
      setError(err.response?.data?.message || "Chuyển quyền Owner thất bại.");
    }
  }

  async function handleLeaveCompany(event: FormEvent) {
    event.preventDefault();
    if (!id) return;
    setError("");
    setMessage("");
    try {
      await membershipService.leaveOrganization(id, leaveReason);
      navigate("/organizations", { replace: true });
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể rời công ty.");
    }
  }

  if (loading) {
    return <div className="cw-container">Đang tải Workspace...</div>;
  }

  if (error && !workspace) {
    return (
      <div className="cw-container">
        <p className="cw-error">{error}</p>
        <Link to="/organizations">Quay lại danh sách tổ chức</Link>
      </div>
    );
  }

  if (!workspace) return null;

  const activeOtherMembers = members.filter(
    (m) => m.status === "active" && m.user_id !== user?.id
  );

  return (
    <div className="cw-container">
      <div className="cw-header">
        <div>
          <Link to="/organizations" className="cw-back">
            ← Danh sách tổ chức
          </Link>
          <h1>{workspace.name}</h1>
          <p>{workspace.description || "Không gian làm việc chung của tổ chức."}</p>
        </div>
        <div className="cw-header-actions">
          <Link
            to={`/organizations/${id}/attendance`}
            className="cw-attendance-link"
          >
            Chấm công
          </Link>
          <Link
            to={`/organizations/${id}/life-hub`}
            className="cw-attendance-link"
          >
            LIFEY World
          </Link>
          <span className="cw-role">
            Vai trò: {permissionsData?.current_role_label || role}
          </span>
        </div>
      </div>

      {error && <p className="cw-error">{error}</p>}
      {message && <p className="cw-success">{message}</p>}

      <nav className="cw-management-tabs" aria-label="Quản lý Company Workspace">
        <button
          type="button"
          className={managementTab === "overview" ? "active" : ""}
          onClick={() => setManagementTab("overview")}
        >
          Tổng quan
        </button>
        <button
          type="button"
          className={managementTab === "members" ? "active" : ""}
          onClick={() => setManagementTab("members")}
        >
          Thành viên
        </button>
        {(permissionsData?.current_permissions.includes("departments.view") ||
          permissionsData?.current_permissions.includes("positions.view") ||
          permissionsData?.current_permissions.includes("employees.view")) && (
          <button
            type="button"
            className={managementTab === "people" ? "active" : ""}
            onClick={() => setManagementTab("people")}
          >
            Nhân sự
          </button>
        )}
        {(permissionsData?.current_permissions.includes("roles.view") ||
          permissionsData?.current_permissions.includes("audits.view")) && (
          <button
            type="button"
            className={managementTab === "rbac" ? "active" : ""}
            onClick={() => setManagementTab("rbac")}
          >
            Phân quyền
          </button>
        )}
      </nav>

      {managementTab === "overview" && canManageWorkspace && (
        <form className="cw-form" onSubmit={handleSubmitWorkspace}>
          <h2>Cập nhật Workspace</h2>
          <label>Tên Workspace</label>
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            minLength={2}
            maxLength={100}
            required
          />
          <label>Mô tả</label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={1000}
            rows={3}
          />
          <label>Logo URL</label>
          <input
            type="url"
            value={logoUrl}
            onChange={(e) => setLogoUrl(e.target.value)}
            maxLength={500}
          />
          <button type="submit" disabled={saving}>
            {saving ? "Đang lưu..." : "Lưu thay đổi"}
          </button>
        </form>
      )}

      {managementTab === "members" && canInvite && (
        <section className="cw-card">
          <h2>Mời thành viên bằng email</h2>
          <form className="cw-form" onSubmit={handleInvite}>
            <input
              type="email"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="email.nhanvien@congty.com"
              required
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as OrgRole)}
            >
              {ASSIGNABLE_ROLES.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
            <button type="submit">Gửi lời mời</button>
          </form>

          {invitations.length > 0 && (
            <div className="cw-meta">
              <h3>Danh sách lời mời</h3>
              {invitations.map((inv) => (
                <div key={inv.id} style={{ marginBottom: 8 }}>
                  <strong>{inv.email}</strong> — {inv.role_label} ({inv.status})
                  {inv.status === "pending" && (
                    <button
                      type="button"
                      style={{ marginLeft: 10 }}
                      onClick={() => void handleCancelInvitation(inv.id)}
                    >
                      Hủy
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {managementTab === "members" && (
      <section className="cw-card">
        <h2>Danh sách thành viên ({members.length})</h2>
        {members.map((m) => (
          <div
            key={m.id}
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 12,
              padding: "10px 0",
              borderBottom: "1px solid #e2e8f0",
              flexWrap: "wrap",
            }}
          >
            <div>
              <strong>{m.full_name || m.email}</strong> ({m.email}) —{" "}
              <span>Trạng thái: {m.status}</span>
            </div>

            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              {canChangeRole && m.role !== "owner" ? (
                <select
                  value={m.role}
                  onChange={(e) =>
                    void handleRoleChange(m.user_id, e.target.value as OrgRole)
                  }
                >
                  {ASSIGNABLE_ROLES.map((r) => (
                    <option key={r.value} value={r.value}>
                      {r.label}
                    </option>
                  ))}
                </select>
              ) : (
                <span>{m.role_label}</span>
              )}

              {canChangeStatus && m.role !== "owner" && m.user_id !== user?.id && (
                <button
                  type="button"
                  onClick={() => void handleStatusToggle(m)}
                >
                  {m.status === "suspended" ? "Mở khóa" : "Khóa"}
                </button>
              )}
            </div>
          </div>
        ))}
      </section>
      )}

      {managementTab === "people" && permissionsData?.current_permissions.includes("departments.view") && (
        <section className="cw-card">
          <h2>Quản lý Phòng ban</h2>
          <form className="cw-form" onSubmit={handleCreateDepartment}>
            <label>Mã phòng ban</label>
            <input value={deptCode} onChange={(e) => setDeptCode(e.target.value)} required />
            <label>Tên phòng ban</label>
            <input value={deptName} onChange={(e) => setDeptName(e.target.value)} required />
            <button type="submit">Thêm phòng ban</button>
          </form>
          {departments.map((dept) => (
            <div key={dept.id} style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "8px 0", borderBottom: "1px solid #e2e8f0" }}>
              <span><strong>{dept.name}</strong> ({dept.code}) — {dept.status}</span>
              <button type="button" onClick={() => void handleToggleDepartment(dept)}>
                {dept.status === "active" ? "Ngừng hoạt động" : "Kích hoạt"}
              </button>
            </div>
          ))}
        </section>
      )}

      {managementTab === "people" && permissionsData?.current_permissions.includes("positions.view") && (
        <section className="cw-card">
          <h2>Quản lý Chức vụ</h2>
          <form className="cw-form" onSubmit={handleCreatePosition}>
            <label>Mã chức vụ</label>
            <input value={posCode} onChange={(e) => setPosCode(e.target.value)} required />
            <label>Tên chức vụ</label>
            <input value={posName} onChange={(e) => setPosName(e.target.value)} required />
            <label>Vai trò gợi ý</label>
            <select value={posLevelHint} onChange={(e) => setPosLevelHint(e.target.value as OrgRole | "")}>
              <option value="">Không xác định</option>
              {ASSIGNABLE_ROLES.map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </select>
            <button type="submit">Thêm chức vụ</button>
          </form>
          {positions.map((position) => (
            <div key={position.id} style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "8px 0", borderBottom: "1px solid #e2e8f0" }}>
              <span><strong>{position.name}</strong> ({position.code}) — {position.level_hint || "Chưa gán vai trò"} — {position.status}</span>
              <button type="button" onClick={() => void handleTogglePosition(position)}>
                {position.status === "active" ? "Ngừng hoạt động" : "Kích hoạt"}
              </button>
            </div>
          ))}
        </section>
      )}

      {managementTab === "people" && permissionsData?.current_permissions.includes("employees.view") && (
        <section className="cw-card">
          <h2>Hồ sơ & Phạm vi nhân viên</h2>
          {employees.map((emp) => (
            <div key={emp.user_id} style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "8px 0", borderBottom: "1px solid #e2e8f0" }}>
              <span>
                <strong>{emp.full_name || emp.email}</strong> — {emp.department_name || "Chưa có phòng ban"} / {emp.position_name || "Chưa có chức vụ"} — {emp.work_status}
              </span>
              <button type="button" onClick={() => openEmployeeDetail(emp)}>Chỉnh sửa hồ sơ</button>
            </div>
          ))}

          {selectedEmployee && (
            <form className="cw-form" onSubmit={handleSaveEmployeeDetail}>
              <h3>Hồ sơ: {selectedEmployee.full_name || selectedEmployee.email}</h3>
              <label>Phòng ban</label>
              <select value={empDeptId} onChange={(e) => setEmpDeptId(e.target.value)}>
                <option value="">Không có</option>
                {departments.filter((dept) => dept.status === "active").map((dept) => (
                  <option key={dept.id} value={dept.id}>{dept.name}</option>
                ))}
              </select>
              <label>Chức vụ</label>
              <select value={empPosId} onChange={(e) => setEmpPosId(e.target.value)}>
                <option value="">Không có</option>
                {positions.filter((position) => position.status === "active").map((position) => (
                  <option key={position.id} value={position.id}>{position.name}</option>
                ))}
              </select>
              <label>Trạng thái công việc</label>
              <select value={empWorkStatus} onChange={(e) => setEmpWorkStatus(e.target.value as EmployeeWorkStatus)}>
                <option value="working">Đang làm việc</option>
                <option value="on_leave">Nghỉ phép</option>
                <option value="suspended">Tạm đình chỉ</option>
                <option value="resigned">Đã nghỉ việc</option>
              </select>
              <fieldset>
                <legend>Phạm vi phòng ban được truy cập</legend>
                {departments.map((dept) => (
                  <label key={dept.id} style={{ display: "block" }}>
                    <input
                      type="checkbox"
                      checked={empScopeDeptIds.includes(dept.id)}
                      onChange={(e) => setEmpScopeDeptIds((current) =>
                        e.target.checked ? [...current, dept.id] : current.filter((value) => value !== dept.id)
                      )}
                    />
                    {dept.name}
                  </label>
                ))}
              </fieldset>
              <fieldset>
                <legend>Thành viên trong nhóm</legend>
                {employees.filter((item) => item.user_id !== selectedEmployee.user_id).map((item) => (
                  <label key={item.user_id} style={{ display: "block" }}>
                    <input
                      type="checkbox"
                      checked={empTeamIds.includes(item.user_id)}
                      onChange={(e) => setEmpTeamIds((current) =>
                        e.target.checked ? [...current, item.user_id] : current.filter((value) => value !== item.user_id)
                      )}
                    />
                    {item.full_name || item.email}
                  </label>
                ))}
              </fieldset>
              <div style={{ display: "flex", gap: 8 }}>
                <button type="submit">Lưu hồ sơ</button>
                <button type="button" onClick={() => setSelectedEmployee(null)}>Đóng</button>
              </div>
            </form>
          )}
        </section>
      )}

      {managementTab === "rbac" && permissionsData?.current_permissions.includes("roles.view") && rbacMatrix && (
        <section className="cw-card">
          <h2>Ma trận RBAC</h2>
          {rbacMatrix.roles.map((policy) => (
            <div key={policy.role} style={{ padding: "12px 0", borderBottom: "1px solid #e2e8f0" }}>
              <h3>{policy.role_label}</h3>
              <p className="cw-meta">Cấp độ: {policy.level}</p>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 8 }}>
                {rbacMatrix.all_permissions.map((permission) => (
                  <label key={permission} style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <input
                      type="checkbox"
                      checked={policy.permissions.includes(permission)}
                      onChange={() => void handleToggleRolePermission(policy.role, policy.permissions, permission)}
                    />
                    {permission}
                  </label>
                ))}
              </div>
            </div>
          ))}
        </section>
      )}

      {managementTab === "rbac" && permissionsData?.current_permissions.includes("audits.view") && (
        <section className="cw-card">
          <h2>Nhật ký thay đổi quyền</h2>
          {audits.length === 0 ? (
            <p className="cw-meta">Chưa có nhật ký thay đổi quyền.</p>
          ) : audits.map((audit) => (
            <div key={audit.id} style={{ padding: "8px 0", borderBottom: "1px solid #e2e8f0" }}>
              <strong>{audit.action}</strong> — Nhân viên: {audit.target_user_id} — Vai trò: {audit.target_role || "-"}
              <div className="cw-meta">Người thực hiện: {audit.actor_id} — {audit.created_at || ""}</div>
              <details>
                <summary>Chi tiết thay đổi</summary>
                <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
                  {JSON.stringify({ before: audit.before, after: audit.after }, null, 2)}
                </pre>
              </details>
            </div>
          ))}
        </section>
      )}

      {isOwner && activeOtherMembers.length > 0 && (
        <form className="cw-form" onSubmit={handleTransferOwnership}>
          <h2>Chuyển quyền Owner</h2>
          <select
            value={newOwnerId}
            onChange={(e) => setNewOwnerId(e.target.value)}
          >
            {activeOtherMembers.map((m) => (
              <option key={m.user_id} value={m.user_id}>
                {m.full_name || m.email} ({m.role_label})
              </option>
            ))}
          </select>
          <button type="submit">Xác nhận chuyển quyền Owner</button>
        </form>
      )}

      {canViewHistory && (
        <section className="cw-card">
          <h2>Lịch sử tham gia & thay đổi thành viên</h2>
          {history.map((h) => (
            <div key={h.id} style={{ padding: "6px 0", fontSize: 13 }}>
              <strong>{h.action}</strong> — {h.email || h.user_id}{" "}
              {h.old_role || h.new_role ? `(${h.old_role || "-"} → ${h.new_role || "-"})` : ""}{" "}
              {h.note ? `- ${h.note}` : ""}
            </div>
          ))}
        </section>
      )}

      <form className="cw-form" onSubmit={handleLeaveCompany}>
        <h2>Rời khỏi công ty</h2>
        <p className="cw-meta">
          Khi rời công ty, trạng thái chuyển sang inactive và lịch sử dữ liệu vẫn được lưu giữ.
        </p>
        <input
          value={leaveReason}
          onChange={(e) => setLeaveReason(e.target.value)}
          placeholder="Lý do rời công ty (tùy chọn)"
          maxLength={250}
        />
        <button type="submit">Rời công ty</button>
      </form>
    </div>
  );
}