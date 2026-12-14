import api from "./api";
import type {
  MembershipHistoryItem,
  OrgInvitation,
  OrgMember,
  OrgRole,
  PermissionsResponse,
} from "../types/membership";

export const membershipService = {
  async getMembers(
    orgId: string,
    params?: { role?: string; status?: string; q?: string }
  ): Promise<OrgMember[]> {
    const res = await api.get(`/organizations/${orgId}/members/`, { params });
    return res.data.members || [];
  },

  async changeMemberRole(
    orgId: string,
    userId: string,
    role: OrgRole
  ): Promise<OrgMember> {
    const res = await api.patch(
      `/organizations/${orgId}/members/${userId}/role/`,
      { role }
    );
    return res.data.member;
  },

  async changeMemberStatus(
    orgId: string,
    userId: string,
    status: "active" | "suspended",
    reason?: string
  ): Promise<OrgMember> {
    const res = await api.patch(
      `/organizations/${orgId}/members/${userId}/status/`,
      { status, reason }
    );
    return res.data.member;
  },

  async leaveOrganization(orgId: string, reason?: string): Promise<string> {
    const res = await api.post(`/organizations/${orgId}/leave/`, { reason });
    return res.data.message;
  },

  async transferOwnership(
    orgId: string,
    newOwnerUserId: string
  ): Promise<string> {
    const res = await api.post(
      `/organizations/${orgId}/transfer-ownership/`,
      { new_owner_user_id: newOwnerUserId }
    );
    return res.data.message;
  },

  async getOrgInvitations(orgId: string): Promise<OrgInvitation[]> {
    const res = await api.get(`/organizations/${orgId}/invitations/`);
    return res.data.invitations || [];
  },

  async sendInvitation(
    orgId: string,
    payload: { email: string; role: OrgRole; expires_days?: number }
  ): Promise<OrgInvitation> {
    const res = await api.post(
      `/organizations/${orgId}/invitations/`,
      payload
    );
    return res.data.invitation;
  },

  async cancelInvitation(orgId: string, invitationId: string): Promise<void> {
    await api.post(
      `/organizations/${orgId}/invitations/${invitationId}/cancel/`
    );
  },

  async getMyInvitations(): Promise<OrgInvitation[]> {
    const res = await api.get("/invitations/my/");
    return res.data.invitations || [];
  },

  async acceptInvitation(invitationId: string): Promise<string> {
    const res = await api.post(`/invitations/${invitationId}/accept/`);
    return res.data.message;
  },

  async rejectInvitation(invitationId: string): Promise<string> {
    const res = await api.post(`/invitations/${invitationId}/reject/`);
    return res.data.message;
  },

  async getHistory(orgId: string): Promise<MembershipHistoryItem[]> {
    const res = await api.get(`/organizations/${orgId}/membership-history/`);
    return res.data.history || [];
  },

  async getPermissions(orgId: string): Promise<PermissionsResponse> {
    const res = await api.get(`/organizations/${orgId}/permissions/`);
    return res.data;
  },
};