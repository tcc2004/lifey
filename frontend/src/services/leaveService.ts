import api from "./api";

export interface LeaveType {
  id: string;
  code: string;
  name: string;
  annual_days: number;
  is_paid: boolean;
  is_unlimited: boolean;
}

export interface LeaveRequest {
  id: string;
  user_id: string;
  leave_type_id: string;
  date_from: string;
  date_to: string;
  reason: string;
  status: "pending" | "approved" | "rejected" | "cancelled";
  created_at: string | null;
}

export const leaveService = {
  async getTypes(orgId: string): Promise<LeaveType[]> {
    const res = await api.get(`/organizations/${orgId}/leave/types/`);
    return res.data.types || [];
  },
  async getRequests(orgId: string): Promise<{ requests: LeaveRequest[]; balance: Record<string, number> }> {
    const res = await api.get(`/organizations/${orgId}/leave/requests/`);
    return { requests: res.data.requests || [], balance: res.data.balance || {} };
  },
  async createRequest(orgId: string, payload: { leave_type_id: string; date_from: string; date_to: string; reason: string }): Promise<LeaveRequest> {
    const res = await api.post(`/organizations/${orgId}/leave/requests/`, payload);
    return res.data.request;
  },
  async review(orgId: string, requestId: string, decision: "approve" | "reject", reviewNote = ""): Promise<void> {
    await api.post(`/organizations/${orgId}/leave/requests/${requestId}/review/`, { decision, review_note: reviewNote });
  },
  async cancel(orgId: string, requestId: string): Promise<void> {
    await api.post(`/organizations/${orgId}/leave/requests/${requestId}/cancel/`);
  },
};
