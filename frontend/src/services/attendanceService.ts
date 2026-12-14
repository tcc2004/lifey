import api from "./api";
import type {
  AttendanceCorrection,
  AttendanceRecord,
  AttendanceStatistics,
  CompanyHoliday,
  ShiftAssignment,
  ShiftSwapRequest,
  WorkSchedule,
} from "../types/attendance";

export const attendanceService = {
  async getSchedules(orgId: string): Promise<WorkSchedule[]> {
    const res = await api.get(`/organizations/${orgId}/attendance/schedules/`);
    return res.data.schedules || [];
  },

  async createSchedule(
    orgId: string,
    payload: {
      code: string;
      name: string;
      start_time: string;
      end_time: string;
      grace_late_minutes?: number;
      early_leave_tolerance_minutes?: number;
      break_minutes?: number;
      is_default?: boolean;
    }
  ): Promise<WorkSchedule> {
    const res = await api.post(`/organizations/${orgId}/attendance/schedules/`, payload);
    return res.data.schedule;
  },

  async updateSchedule(
    orgId: string,
    scheduleId: string,
    payload: Partial<{
      name: string;
      start_time: string;
      end_time: string;
      grace_late_minutes: number;
      early_leave_tolerance_minutes: number;
      break_minutes: number;
      working_days: number[];
      is_default: boolean;
      status: "active" | "inactive";
    }>
  ): Promise<WorkSchedule> {
    const res = await api.patch(
      `/organizations/${orgId}/attendance/schedules/${scheduleId}/`,
      payload
    );
    return res.data.schedule;
  },

  async getAssignments(orgId: string): Promise<ShiftAssignment[]> {
    const res = await api.get(`/organizations/${orgId}/attendance/assignments/`);
    return res.data.assignments || [];
  },

  async assignShift(
    orgId: string,
    payload: { user_id?: string; user_ids?: string[]; department_id?: string; schedule_id: string; effective_from: string; effective_to?: string }
  ): Promise<ShiftAssignment | { assignments: ShiftAssignment[]; count: number }> {
    const res = await api.post(`/organizations/${orgId}/attendance/assignments/`, payload);
    return res.data.assignment;
  },

  async getHolidays(orgId: string): Promise<CompanyHoliday[]> {
    const res = await api.get(`/organizations/${orgId}/attendance/holidays/`);
    return res.data.holidays || [];
  },

  async createHoliday(
    orgId: string,
    payload: { date: string; name: string; holiday_type?: "public" | "company" | "personal_leave"; is_recurring?: boolean }
  ): Promise<CompanyHoliday> {
    const res = await api.post(`/organizations/${orgId}/attendance/holidays/`, payload);
    return res.data.holiday;
  },

  async updateHoliday(
    orgId: string,
    holidayId: string,
    payload: Partial<{ date: string; name: string; holiday_type: "public" | "company" | "personal_leave"; is_recurring: boolean; status: "active" | "inactive" }>
  ): Promise<CompanyHoliday> {
    const res = await api.patch(`/organizations/${orgId}/attendance/holidays/${holidayId}/`, payload);
    return res.data.holiday;
  },

  async getShiftSwaps(orgId: string): Promise<ShiftSwapRequest[]> {
    const res = await api.get(`/organizations/${orgId}/attendance/shift-swaps/`);
    return res.data.swaps || [];
  },

  async createShiftSwap(
    orgId: string,
    payload: { target_user_id: string; work_date: string; target_work_date: string; reason: string }
  ): Promise<ShiftSwapRequest> {
    const res = await api.post(`/organizations/${orgId}/attendance/shift-swaps/`, payload);
    return res.data.swap;
  },

  async reviewShiftSwap(orgId: string, swapId: string, decision: "approve" | "reject", reviewNote = ""): Promise<ShiftSwapRequest> {
    const res = await api.post(`/organizations/${orgId}/attendance/shift-swaps/${swapId}/review/`, {
      decision,
      review_note: reviewNote,
    });
    return res.data.swap;
  },

  async checkIn(orgId: string, note = ""): Promise<AttendanceRecord> {
    const client_request_id = `in-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const res = await api.post(`/organizations/${orgId}/attendance/check-in/`, {
      client_request_id,
      note,
    });
    return res.data.record;
  },

  async checkOut(orgId: string, note = ""): Promise<AttendanceRecord> {
    const client_request_id = `out-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const res = await api.post(`/organizations/${orgId}/attendance/check-out/`, {
      client_request_id,
      note,
    });
    return res.data.record;
  },

  async getRecords(
    orgId: string,
    params?: { month?: string; user_id?: string; status?: string }
  ): Promise<{ records: AttendanceRecord[]; statistics: AttendanceStatistics }> {
    const res = await api.get(`/organizations/${orgId}/attendance/records/`, { params });
    return {
      records: res.data.records || [],
      statistics: res.data.statistics,
    };
  },

  async getCalendar(
    orgId: string,
    month: string,
    userId?: string
  ): Promise<{ days: Record<string, AttendanceRecord>; statistics: AttendanceStatistics }> {
    const res = await api.get(`/organizations/${orgId}/attendance/calendar/`, {
      params: { month, user_id: userId || "" },
    });
    return {
      days: res.data.days || {},
      statistics: res.data.statistics,
    };
  },

  async getCorrections(orgId: string, status?: string): Promise<AttendanceCorrection[]> {
    const res = await api.get(`/organizations/${orgId}/attendance/corrections/`, {
      params: status ? { status } : {},
    });
    return res.data.corrections || [];
  },

  async submitCorrection(
    orgId: string,
    payload: {
      work_date: string;
      request_type: "missing_checkin" | "missing_checkout" | "time_adjustment" | "overtime";
      requested_check_in_at?: string;
      requested_check_out_at?: string;
      requested_overtime_minutes?: number;
      reason: string;
    }
  ): Promise<AttendanceCorrection> {
    const res = await api.post(`/organizations/${orgId}/attendance/corrections/`, payload);
    return res.data.correction;
  },

  async getTimesheet(orgId: string, month: string, userId = ""): Promise<{
    month: string;
    daily: Array<{ work_date: string; user_id: string; worked_minutes: number; late_minutes: number; early_leave_minutes: number; overtime_minutes: number; status: string }>;
    totals: Record<string, number>;
    locked: boolean;
  }> {
    const res = await api.get(`/organizations/${orgId}/attendance/timesheet/`, {
      params: { month, user_id: userId },
    });
    return res.data;
  },

  async setTimesheetLock(orgId: string, month: string, locked: boolean): Promise<void> {
    await api.post(`/organizations/${orgId}/attendance/timesheet/lock/`, { month, locked });
  },

  async reviewCorrection(
    orgId: string,
    correctionId: string,
    decision: "approve" | "reject",
    reviewNote = ""
  ): Promise<AttendanceCorrection> {
    const res = await api.post(
      `/organizations/${orgId}/attendance/corrections/${correctionId}/review/`,
      { decision, review_note: reviewNote }
    );
    return res.data.correction;
  },

  async exportExcel(orgId: string, month: string, userId?: string): Promise<void> {
    const res = await api.get(`/organizations/${orgId}/attendance/export/`, {
      params: { month, user_id: userId || "" },
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `attendance_${month}.xlsx`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};