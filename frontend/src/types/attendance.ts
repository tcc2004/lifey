export interface WorkSchedule {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  start_time: string;
  end_time: string;
  grace_late_minutes: number;
  early_leave_tolerance_minutes: number;
  break_minutes: number;
  working_days: number[];
  timezone: string;
  is_default: boolean;
  status: "active" | "inactive";
}

export interface ShiftAssignment {
  id: string;
  user_id: string;
  user_full_name: string;
  schedule_id: string;
  schedule_name: string;
  effective_from: string;
  effective_to: string | null;
}

export interface AttendanceRecord {
  id: string;
  organization_id: string;
  user_id: string;
  full_name: string;
  email: string;
  role: string;
  work_date: string;
  schedule_snapshot: Partial<WorkSchedule>;
  check_in_at_utc: string | null;
  check_out_at_utc: string | null;
  check_in_local: string | null;
  check_out_local: string | null;
  late_minutes: number;
  early_leave_minutes: number;
  worked_minutes: number;
  overtime_minutes: number;
  status:
    | "present"
    | "late"
    | "early_leave"
    | "late_and_early"
    | "missing_checkout"
    | "missing_checkin"
    | "absent"
    | "adjusted";
  note: string;
}

export interface CompanyHoliday {
  id: string;
  organization_id: string;
  date: string;
  name: string;
  holiday_type: "public" | "company" | "personal_leave";
  is_recurring: boolean;
  status: "active" | "inactive";
}

export interface ShiftSwapRequest {
  id: string;
  organization_id: string;
  requester_user_id: string;
  target_user_id: string;
  work_date: string;
  target_work_date: string;
  reason: string;
  status: "pending" | "approved" | "rejected";
  reviewed_by: string | null;
  review_note: string;
  created_at: string | null;
}

export interface AttendanceStatistics {
  total_records: number;
  present_days: number;
  late_days: number;
  early_leave_days: number;
  missing_attendance_days: number;
  total_worked_hours: number;
  total_overtime_hours: number;
}

export interface AttendanceCorrection {
  id: string;
  organization_id: string;
  user_id: string;
  user_full_name: string;
  user_email: string;
  work_date: string;
  request_type: "missing_checkin" | "missing_checkout" | "time_adjustment" | "overtime";
  requested_check_in_local: string | null;
  requested_check_out_local: string | null;
  requested_overtime_minutes: number;
  reason: string;
  status: "pending" | "approved" | "rejected";
  reviewed_by: string | null;
  review_note: string;
  created_at: string | null;
}