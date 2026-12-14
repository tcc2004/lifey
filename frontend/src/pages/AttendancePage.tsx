import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { attendanceService } from "../services/attendanceService";
import { membershipService } from "../services/membershipService";
import { employeePermissionService } from "../services/employeePermissionService";
import type {
  AttendanceCorrection,
  AttendanceRecord,
  AttendanceStatistics,
  CompanyHoliday,
  ShiftAssignment,
  ShiftSwapRequest,
  WorkSchedule,
} from "../types/attendance";
import type { DepartmentItem, EmployeeRecord } from "../types/employeePermission";
import type { OrgRole } from "../types/membership";

const STATUS_META: Record<
  AttendanceRecord["status"],
  { label: string; badgeClass: string }
> = {
  present: {
    label: "Đúng giờ",
    badgeClass: "bg-emerald-100 text-emerald-800 border-emerald-200",
  },
  late: {
    label: "Đi muộn",
    badgeClass: "bg-amber-100 text-amber-800 border-amber-200",
  },
  early_leave: {
    label: "Về sớm",
    badgeClass: "bg-orange-100 text-orange-800 border-orange-200",
  },
  late_and_early: {
    label: "Muộn & Về sớm",
    badgeClass: "bg-rose-100 text-rose-800 border-rose-200",
  },
  missing_checkout: {
    label: "Thiếu Check-out",
    badgeClass: "bg-red-100 text-red-800 border-red-200",
  },
  missing_checkin: {
    label: "Thiếu Check-in",
    badgeClass: "bg-red-100 text-red-800 border-red-200",
  },
  absent: {
    label: "Vắng mặt",
    badgeClass: "bg-slate-200 text-slate-700 border-slate-300",
  },
  adjusted: {
    label: "Đã điều chỉnh",
    badgeClass: "bg-sky-100 text-sky-800 border-sky-200",
  },
};

const REQUEST_TYPE_LABELS: Record<AttendanceCorrection["request_type"], string> = {
  missing_checkin: "Bổ sung Check-in",
  missing_checkout: "Bổ sung Check-out",
  time_adjustment: "Điều chỉnh giờ vào / ra",
  overtime: "Đăng ký tăng ca (OT)",
};

function getCurrentMonthStr(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  return `${y}-${m}`;
}

function getTodayStr(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function formatTimeOnly(isoLocal: string | null): string {
  if (!isoLocal) return "--:--:--";
  const timePart = isoLocal.split("T")[1];
  return timePart ? timePart.slice(0, 8) : isoLocal;
}

export default function AttendancePage() {
  const { id: orgId } = useParams<{ id: string }>();
  const { user } = useAuth();

  // Quyền hạn & vai trò hiện tại
  const [currentRole, setCurrentRole] = useState<OrgRole>("employee");
  const [currentPermissions, setCurrentPermissions] = useState<string[]>([]);

  // Dữ liệu chính
  const [schedules, setSchedules] = useState<WorkSchedule[]>([]);
  const [assignments, setAssignments] = useState<ShiftAssignment[]>([]);
  const [scopedEmployees, setEmployees] = useState<EmployeeRecord[]>([]);
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [records, setRecords] = useState<AttendanceRecord[]>([]);
  const [holidays, setHolidays] = useState<CompanyHoliday[]>([]);
  const [shiftSwaps, setShiftSwaps] = useState<ShiftSwapRequest[]>([]);
  const [calendarDays, setCalendarDays] = useState<Record<string, AttendanceRecord>>({});
  const [statistics, setStatistics] = useState<AttendanceStatistics>({
    total_records: 0,
    present_days: 0,
    late_days: 0,
    early_leave_days: 0,
    missing_attendance_days: 0,
    total_worked_hours: 0,
    total_overtime_hours: 0,
  });
  const [corrections, setCorrections] = useState<AttendanceCorrection[]>([]);
  const [timesheet, setTimesheet] = useState<{
    month: string;
    totals: Record<string, number>;
    locked: boolean;
  }>({ month: getCurrentMonthStr(), totals: {}, locked: false });

  // Bộ lọc
  const [selectedMonth, setSelectedMonth] = useState<string>(getCurrentMonthStr());
  const [selectedUserId, setSelectedUserId] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState<string>("");

  // State thao tác nhanh Check-in / Check-out
  const [punchNote, setPunchNote] = useState<string>("");
  const [punchLoading, setPunchLoading] = useState<boolean>(false);

  // Form tạo ca làm việc
  const [schCode, setSchCode] = useState<string>("");
  const [schName, setSchName] = useState<string>("");
  const [schStart, setSchStart] = useState<string>("08:30");
  const [schEnd, setSchEnd] = useState<string>("17:30");
  const [schGraceLate, setSchGraceLate] = useState<number>(10);
  const [schIsDefault, setSchIsDefault] = useState<boolean>(false);

  // Form phân ca
  const [assignUserId, setAssignUserId] = useState<string>("");
  const [assignDepartmentId, setAssignDepartmentId] = useState<string>("");
  const [assignScheduleId, setAssignScheduleId] = useState<string>("");
  const [assignFrom, setAssignFrom] = useState<string>(getTodayStr());
  const [assignTo, setAssignTo] = useState<string>("");

  // Form gửi yêu cầu điều chỉnh / OT
  const [corrWorkDate, setCorrWorkDate] = useState<string>(getTodayStr());
  const [corrType, setCorrType] =
    useState<AttendanceCorrection["request_type"]>("missing_checkout");
  const [corrCheckIn, setCorrCheckIn] = useState<string>("08:30");
  const [corrCheckOut, setCorrCheckOut] = useState<string>("17:30");
  const [corrOtMinutes, setCorrOtMinutes] = useState<number>(60);
  const [corrReason, setCorrReason] = useState<string>("");
  const [holidayDate, setHolidayDate] = useState<string>(getTodayStr());
  const [holidayName, setHolidayName] = useState<string>("");
  const [swapTargetUserId, setSwapTargetUserId] = useState<string>("");
  const [swapWorkDate, setSwapWorkDate] = useState<string>(getTodayStr());
  const [swapTargetDate, setSwapTargetDate] = useState<string>(getTodayStr());
  const [swapReason, setSwapReason] = useState<string>("");

  // UI feedback
  const [loading, setLoading] = useState<boolean>(true);
  const [exporting, setExporting] = useState<boolean>(false);
  const [message, setMessage] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [currentTime, setCurrentTime] = useState<Date>(new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setCurrentTime(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const canManageSchedule =
    currentRole === "owner" ||
    currentRole === "company_admin" ||
    currentPermissions.includes("attendance.manage");

  const canApproveCorrections =
    ["owner", "company_admin", "l1_director", "l2_manager", "l3_leader"].includes(
      currentRole
    ) || currentPermissions.includes("attendance.manage");

  const canFilterEmployees =
    currentRole !== "employee" && scopedEmployees.length > 1;

  // Bản ghi chấm công hôm nay của chính user đang đăng nhập
  const todayStr = getTodayStr();
  const todayRecord = useMemo(() => {
    const myId = String(user?.id || "");
    return (
      records.find((r) => r.user_id === myId && r.work_date === todayStr) ||
      calendarDays[todayStr] ||
      null
    );
  }, [records, calendarDays, user?.id, todayStr]);

  // Ca làm việc đang áp dụng hôm nay cho user hiện tại
  const todaySchedule = useMemo(() => {
    if (todayRecord?.schedule_snapshot?.name) {
      return todayRecord.schedule_snapshot;
    }
    const myId = String(user?.id || "");
    const activeAssign = assignments.find(
      (a) =>
        a.user_id === myId &&
        a.effective_from <= todayStr &&
        (!a.effective_to || a.effective_to >= todayStr)
    );
    if (activeAssign) {
      const matched = schedules.find((s) => s.id === activeAssign.schedule_id);
      if (matched) return matched;
    }
    return schedules.find((s) => s.is_default && s.status === "active") || schedules[0] || null;
  }, [todayRecord, assignments, schedules, user?.id, todayStr]);

  // Danh sách ngày trong tháng để render Lịch chấm công (YYYY-MM)
  const monthDaysGrid = useMemo(() => {
    const [yStr, mStr] = selectedMonth.split("-");
    const year = Number(yStr);
    const month = Number(mStr);
    if (!year || !month) return [];
    const totalDays = new Date(year, month, 0).getDate();
    const list: { dateStr: string; dayNum: number; weekday: string }[] = [];
    const weekdayNames = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"];
    for (let d = 1; d <= totalDays; d++) {
      const dt = new Date(year, month - 1, d);
      const dateStr = `${year}-${String(month).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      list.push({
        dateStr,
        dayNum: d,
        weekday: weekdayNames[dt.getDay()],
      });
    }
    return list;
  }, [selectedMonth]);

  async function loadAllData() {
    if (!orgId) return;
    setLoading(true);
    setError("");
    try {
      const permInfo = await membershipService.getPermissions(orgId);
      setCurrentRole(permInfo.current_role);
      setCurrentPermissions(permInfo.current_permissions || []);

      const calendarTargetUser =
        selectedUserId || (permInfo.current_role === "employee" ? String(user?.id || "") : "");

      const [schList, assignList, empList, deptList, holidayList, swapList, recData, calData, corrList, timesheetData] =
        await Promise.all([
          attendanceService.getSchedules(orgId).catch(() => []),
          attendanceService.getAssignments(orgId).catch(() => []),
          employeePermissionService.getEmployees(orgId).catch(() => []),
          employeePermissionService.getDepartments(orgId).catch(() => []),
          attendanceService.getHolidays(orgId).catch(() => []),
          attendanceService.getShiftSwaps(orgId).catch(() => []),
          attendanceService.getRecords(orgId, {
            month: selectedMonth,
            user_id: selectedUserId || undefined,
            status: statusFilter || undefined,
          }),
          attendanceService.getCalendar(
            orgId,
            selectedMonth,
            calendarTargetUser || String(user?.id || "")
          ),
          attendanceService.getCorrections(orgId).catch(() => []),
          attendanceService.getTimesheet(orgId, selectedMonth, calendarTargetUser).catch(() => ({ month: selectedMonth, daily: [], totals: {}, locked: false })),
        ]);

      setSchedules(schList);
      setAssignments(assignList);
      setEmployees(empList);
      setDepartments(deptList);
      setHolidays(holidayList);
      setShiftSwaps(swapList);
      setRecords(recData.records);
      setStatistics(recData.statistics);
      setCalendarDays(calData.days);
      setCorrections(corrList);
      setTimesheet(timesheetData);

      if (!assignScheduleId && schList.length > 0) {
        setAssignScheduleId(schList[0].id);
      }
      if (!assignUserId && empList.length > 0) {
        setAssignUserId(empList[0].user_id);
      }
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể tải dữ liệu chấm công.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAllData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [orgId, selectedMonth, selectedUserId, statusFilter]);

  // 1. Check-in / Check-out nhanh
  async function handleCheckIn() {
    if (!orgId || punchLoading || todayRecord?.check_in_at_utc) return;
    setPunchLoading(true);
    setError("");
    setMessage("");
    try {
      await attendanceService.checkIn(orgId, punchNote);
      setPunchNote("");
      setMessage("Check-in thành công!");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Check-in thất bại.");
    } finally {
      setPunchLoading(false);
    }
  }

  async function handleCheckOut() {
    if (
      !orgId ||
      punchLoading ||
      !todayRecord?.check_in_at_utc ||
      todayRecord?.check_out_at_utc
    ) {
      return;
    }
    setPunchLoading(true);
    setError("");
    setMessage("");
    try {
      await attendanceService.checkOut(orgId, punchNote);
      setPunchNote("");
      setMessage("Check-out thành công!");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Check-out thất bại.");
    } finally {
      setPunchLoading(false);
    }
  }

  // 2. Xuất báo cáo Excel (.xlsx)
  async function handleExportExcel() {
    if (!orgId || exporting) return;
    setExporting(true);
    setError("");
    try {
      await attendanceService.exportExcel(
        orgId,
        selectedMonth,
        selectedUserId || undefined
      );
      setMessage(`Đã tải xuống báo cáo chấm công tháng ${selectedMonth}.`);
    } catch (err: any) {
      setError(err.response?.data?.message || "Xuất Excel thất bại.");
    } finally {
      setExporting(false);
    }
  }

  // 3. Gửi yêu cầu điều chỉnh / OT
  async function handleSubmitCorrection(e: FormEvent) {
    e.preventDefault();
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      const tzOffset = "+07:00";
      const payload: Parameters<typeof attendanceService.submitCorrection>[1] = {
        work_date: corrWorkDate,
        request_type: corrType,
        reason: corrReason,
      };
      if (corrType === "missing_checkin" || corrType === "time_adjustment") {
        payload.requested_check_in_at = `${corrWorkDate}T${corrCheckIn}:00${tzOffset}`;
      }
      if (corrType === "missing_checkout" || corrType === "time_adjustment") {
        payload.requested_check_out_at = `${corrWorkDate}T${corrCheckOut}:00${tzOffset}`;
      }
      if (corrType === "overtime") {
        payload.requested_overtime_minutes = Number(corrOtMinutes);
      }

      await attendanceService.submitCorrection(orgId, payload);
      setCorrReason("");
      setMessage("Đã gửi yêu cầu điều chỉnh chấm công.");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể gửi yêu cầu điều chỉnh.");
    }
  }

  // 4. Phê duyệt / Từ chối điều chỉnh
  async function handleReviewCorrection(
    correctionId: string,
    decision: "approve" | "reject"
  ) {
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await attendanceService.reviewCorrection(
        orgId,
        correctionId,
        decision,
        decision === "approve" ? "Đã duyệt theo giải trình" : "Không đủ căn cứ điều chỉnh"
      );
      setMessage(
        decision === "approve"
          ? "Đã phê duyệt yêu cầu điều chỉnh."
          : "Đã từ chối yêu cầu điều chỉnh."
      );
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Xử lý phê duyệt thất bại.");
    }
  }

  // 5. Tạo ca làm việc & Phân ca
  async function handleCreateSchedule(e: FormEvent) {
    e.preventDefault();
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await attendanceService.createSchedule(orgId, {
        code: schCode,
        name: schName,
        start_time: schStart,
        end_time: schEnd,
        grace_late_minutes: Number(schGraceLate),
        is_default: schIsDefault,
      });
      setSchCode("");
      setSchName("");
      setSchIsDefault(false);
      setMessage("Đã tạo ca làm việc mới.");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Tạo ca làm việc thất bại.");
    }
  }

  async function handleAssignShift(e: FormEvent) {
    e.preventDefault();
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await attendanceService.assignShift(orgId, {
        user_id: assignDepartmentId ? undefined : assignUserId,
        department_id: assignDepartmentId || undefined,
        schedule_id: assignScheduleId,
        effective_from: assignFrom,
        effective_to: assignTo || undefined,
      });
      setMessage("Đã phân ca làm việc cho nhân viên.");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Phân ca thất bại.");
    }
  }

  async function handleToggleSchedule(schedule: WorkSchedule) {
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await attendanceService.updateSchedule(orgId, schedule.id, {
        status: schedule.status === "active" ? "inactive" : "active",
      });
      setMessage(schedule.status === "active" ? "Đã ngừng sử dụng ca." : "Đã kích hoạt ca.");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Cập nhật ca làm việc thất bại.");
    }
  }

  async function handleCreateHoliday(e: FormEvent) {
    e.preventDefault();
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await attendanceService.createHoliday(orgId, { date: holidayDate, name: holidayName });
      setHolidayName("");
      setMessage("Đã thêm ngày nghỉ.");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Thêm ngày nghỉ thất bại.");
    }
  }

  async function handleCreateShiftSwap(e: FormEvent) {
    e.preventDefault();
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await attendanceService.createShiftSwap(orgId, {
        target_user_id: swapTargetUserId,
        work_date: swapWorkDate,
        target_work_date: swapTargetDate,
        reason: swapReason,
      });
      setSwapReason("");
      setMessage("Đã gửi yêu cầu đổi ca.");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Gửi yêu cầu đổi ca thất bại.");
    }
  }

  async function handleReviewSwap(swapId: string, decision: "approve" | "reject") {
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await attendanceService.reviewShiftSwap(orgId, swapId, decision);
      setMessage(decision === "approve" ? "Đã phê duyệt đổi ca." : "Đã từ chối đổi ca.");
      await loadAllData();
    } catch (err: any) {
      setError(err.response?.data?.message || "Xử lý đổi ca thất bại.");
    }
  }

  const hasCheckedInToday = Boolean(todayRecord?.check_in_at_utc);
  const hasCheckedOutToday = Boolean(todayRecord?.check_out_at_utc);

  function scrollToAttendanceSection(sectionId: string) {
    document.getElementById(sectionId)?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }

  const liveWorkedMinutes = useMemo(() => {
    if (!todayRecord?.check_in_at_utc) return todayRecord?.worked_minutes || 0;
    const checkIn = new Date(todayRecord.check_in_at_utc);
    if (Number.isNaN(checkIn.getTime())) return todayRecord.worked_minutes || 0;
    if (todayRecord.check_out_at_utc) return todayRecord.worked_minutes || 0;
    return Math.max(
      todayRecord.worked_minutes || 0,
      Math.floor((currentTime.getTime() - checkIn.getTime()) / 60000)
    );
  }, [currentTime, todayRecord]);

  return (
    <div className="attendance-page min-h-screen bg-slate-50 text-slate-900">
      <div className="attendance-shell max-w-7xl mx-auto px-4 py-8 space-y-6">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
          <div>
            <div className="flex items-center gap-3 text-sm text-slate-500 mb-1">
              <Link
                to={`/organizations/${orgId}/workspace`}
                className="text-indigo-600 hover:underline font-medium"
              >
                ← Quay lại Company Workspace
              </Link>
              <span>•</span>
              <span>Vai trò: <strong className="uppercase text-slate-700">{currentRole}</strong></span>
            </div>
            <h1 className="text-2xl font-bold text-slate-900">
              Chấm công & Quản lý thời gian làm việc
            </h1>
          </div>

          <button
            type="button"
            onClick={handleExportExcel}
            disabled={exporting}
            className="px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-sm font-semibold shadow-sm transition"
          >
            {exporting ? "Đang xuất..." : `Xuất Excel (${selectedMonth})`}
          </button>
        </div>

        {/* Thông báo */}
        {message && (
          <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-medium">
            {message}
          </div>
        )}
        {error && (
          <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-sm font-medium">
            {error}
          </div>
        )}

        <nav className="attendance-section-nav" aria-label="Các khu vực chấm công">
          <button type="button" onClick={() => scrollToAttendanceSection("attendance-punch")}>
            Chấm công hôm nay
          </button>
          <button type="button" onClick={() => scrollToAttendanceSection("attendance-statistics")}>
            Thống kê tháng
          </button>
          <button type="button" onClick={() => scrollToAttendanceSection("attendance-timesheet")}>
            Bảng công
          </button>
          <button type="button" onClick={() => scrollToAttendanceSection("attendance-history")}>
            Lịch & lịch sử
          </button>
          <button type="button" onClick={() => scrollToAttendanceSection("attendance-corrections")}>
            Điều chỉnh & duyệt
          </button>
          {canManageSchedule && (
            <button type="button" onClick={() => scrollToAttendanceSection("attendance-shifts")}>
              Ca làm việc
            </button>
          )}
        </nav>

        {/* KHỐI 1: THẺ CHECK-IN / CHECK-OUT NHANH TRONG NGÀY */}
        <section id="attendance-punch" className="attendance-section bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
          <div className="attendance-punch-layout">
            <div className="attendance-punch-main">
              <div className="attendance-live-time">
                <span>{currentTime.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}</span>
                <small>
                  {currentTime.toLocaleDateString("vi-VN", { weekday: "long", day: "2-digit", month: "2-digit", year: "numeric" })}
                </small>
              </div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-slate-900">
                  Chấm công hôm nay
                </h2>
                {todayRecord && (
                  <span
                    className={`px-2.5 py-0.5 text-xs font-semibold rounded-full border ${
                      STATUS_META[todayRecord.status]?.badgeClass || ""
                    }`}
                  >
                    {STATUS_META[todayRecord.status]?.label || todayRecord.status}
                  </span>
                )}
              </div>

              <p className="text-sm text-slate-600">
                Ca áp dụng:{" "}
                <strong className="text-slate-900">
                  {todaySchedule
                    ? `${todaySchedule.name} (${todaySchedule.start_time} - ${todaySchedule.end_time})`
                    : "Chưa gán ca"}
                </strong>
                {todaySchedule?.timezone ? ` • Múi giờ: ${todaySchedule.timezone}` : ""}
              </p>

              <div className="attendance-punch-metrics">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Thời gian đã làm</div>
                  <div className="font-bold text-slate-900">
                    {(liveWorkedMinutes / 60).toFixed(1)} giờ
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Giờ vào</div>
                  <div className="font-bold text-slate-900">
                    {formatTimeOnly(todayRecord?.check_in_local || null)}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Giờ ra</div>
                  <div className="font-bold text-slate-900">
                    {formatTimeOnly(todayRecord?.check_out_local || null)}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Đi muộn</div>
                  <div className="font-bold text-amber-700">
                    {todayRecord?.late_minutes ?? 0} phút
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Về sớm</div>
                  <div className="font-bold text-orange-700">
                    {todayRecord?.early_leave_minutes ?? 0} phút
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="text-xs text-slate-500">Làm thêm (OT)</div>
                  <div className="font-bold text-indigo-700">
                    {todayRecord?.overtime_minutes ?? 0} phút
                  </div>
                </div>
              </div>
            </div>

            <div className="w-full lg:w-80 space-y-3">
              <input
                type="text"
                value={punchNote}
                onChange={(e) => setPunchNote(e.target.value)}
                placeholder="Ghi chú ca làm việc (tùy chọn)..."
                disabled={hasCheckedInToday && hasCheckedOutToday}
                className="w-full px-3.5 py-2 text-sm rounded-xl border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:bg-slate-100"
              />
              <div className="grid grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={handleCheckIn}
                  disabled={punchLoading || hasCheckedInToday}
                  className="py-2.5 px-4 rounded-xl bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-300 disabled:cursor-not-allowed text-white text-sm font-semibold transition"
                >
                  {hasCheckedInToday ? "Đã Check-in" : "Check-in"}
                </button>
                <button
                  type="button"
                  onClick={handleCheckOut}
                  disabled={punchLoading || !hasCheckedInToday || hasCheckedOutToday}
                  className="py-2.5 px-4 rounded-xl bg-slate-900 hover:bg-slate-800 disabled:bg-slate-300 disabled:cursor-not-allowed text-white text-sm font-semibold transition"
                >
                  {hasCheckedOutToday ? "Đã Check-out" : "Check-out"}
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* KHỐI 2: THỐNG KÊ THÁNG (5 THẺ SỐ LIỆU) */}
        <section id="attendance-statistics" className="attendance-section grid grid-cols-2 md:grid-cols-5 gap-4">
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Đúng giờ / Đã duyệt</div>
            <div className="text-2xl font-bold text-emerald-600 mt-1">
              {statistics.present_days} <span className="text-xs font-normal text-slate-500">ngày</span>
            </div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Đi muộn</div>
            <div className="text-2xl font-bold text-amber-600 mt-1">
              {statistics.late_days} <span className="text-xs font-normal text-slate-500">lượt</span>
            </div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Về sớm</div>
            <div className="text-2xl font-bold text-orange-600 mt-1">
              {statistics.early_leave_days} <span className="text-xs font-normal text-slate-500">lượt</span>
            </div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Thiếu lượt chấm công</div>
            <div className="text-2xl font-bold text-rose-600 mt-1">
              {statistics.missing_attendance_days} <span className="text-xs font-normal text-slate-500">ngày</span>
            </div>
          </div>
          <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm col-span-2 md:col-span-1">
            <div className="text-xs font-medium text-slate-500">Tổng giờ công & OT</div>
            <div className="text-xl font-bold text-indigo-600 mt-1">
              {statistics.total_worked_hours}h{" "}
              <span className="text-xs font-semibold text-slate-600">
                (+{statistics.total_overtime_hours}h OT)
              </span>
            </div>
          </div>
        </section>

        {/* KHỐI 3: LỊCH CHẤM CÔNG THÁNG & BẢNG LỊCH SỬ CHẤM CÔNG */}
        <section id="attendance-timesheet" className="attendance-section bg-white p-6 rounded-2xl border border-slate-200 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold">Timesheet tháng {timesheet.month}</h2>
              <p className="text-sm text-slate-500">
                Công: {timesheet.totals.work_days || 0} · Giờ làm: {timesheet.totals.worked_hours || 0}h · OT: {timesheet.totals.overtime_hours || 0}h
              </p>
            </div>
            {canManageSchedule && (
              <button
                type="button"
                onClick={async () => {
                  if (!orgId) return;
                  try {
                    await attendanceService.setTimesheetLock(orgId, selectedMonth, !timesheet.locked);
                    await loadAllData();
                  } catch (err: any) {
                    setError(err.response?.data?.message || "Cập nhật khóa bảng công thất bại.");
                  }
                }}
                className="px-4 py-2.5 rounded-xl bg-slate-900 text-white text-sm font-semibold"
              >
                {timesheet.locked ? "Mở khóa bảng công" : "Khóa bảng công"}
              </button>
            )}
          </div>
        </section>

        <section id="attendance-history" className="attendance-section bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <h2 className="text-lg font-bold text-slate-900">
              Lịch & Lịch sử chấm công
            </h2>

            {/* Thanh lọc theo tháng, nhân viên trong phạm vi, trạng thái */}
            <div className="flex flex-wrap items-center gap-3">
              <input
                type="month"
                value={selectedMonth}
                onChange={(e) => setSelectedMonth(e.target.value)}
                className="px-3 py-2 text-sm rounded-xl border border-slate-300"
              />

              {canFilterEmployees && (
                <select
                  value={selectedUserId}
                  onChange={(e) => setSelectedUserId(e.target.value)}
                  className="px-3 py-2 text-sm rounded-xl border border-slate-300"
                >
                  <option value="">Tất cả nhân viên trong phạm vi</option>
                  {scopedEmployees.map((emp) => (
                    <option key={emp.user_id} value={emp.user_id}>
                      {emp.full_name || emp.email} ({emp.role_label})
                    </option>
                  ))}
                </select>
              )}

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-3 py-2 text-sm rounded-xl border border-slate-300"
              >
                <option value="">Tất cả trạng thái</option>
                <option value="present">Đúng giờ</option>
                <option value="late">Đi muộn</option>
                <option value="early_leave">Về sớm</option>
                <option value="missing_checkout">Thiếu Check-out</option>
                <option value="missing_checkin">Thiếu Check-in</option>
                <option value="adjusted">Đã điều chỉnh</option>
              </select>
            </div>
          </div>

          {/* Lưới lịch tháng YYYY-MM */}
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
              Lịch chấm công tháng {selectedMonth}
            </div>
            <div className="grid grid-cols-7 sm:grid-cols-10 md:grid-cols-16 gap-2">
              {monthDaysGrid.map((d) => {
                const rec = calendarDays[d.dateStr];
                const meta = rec ? STATUS_META[rec.status] : null;
                return (
                  <div
                    key={d.dateStr}
                    title={
                      rec
                        ? `${d.dateStr}: ${meta?.label} (${formatTimeOnly(
                            rec.check_in_local
                          )} - ${formatTimeOnly(rec.check_out_local)})`
                        : `${d.dateStr}: Chưa có dữ liệu`
                    }
                    className={`p-2 rounded-xl border text-center text-xs ${
                      meta
                        ? meta.badgeClass
                        : "bg-slate-50 border-slate-200 text-slate-400"
                    }`}
                  >
                    <div className="font-bold">{d.dayNum}</div>
                    <div className="text-[10px]">{d.weekday}</div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Bảng lịch sử chi tiết */}
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 text-xs uppercase">
                  <th className="py-3 px-3">Ngày</th>
                  <th className="py-3 px-3">Nhân viên</th>
                  <th className="py-3 px-3">Ca làm việc</th>
                  <th className="py-3 px-3">Vào</th>
                  <th className="py-3 px-3">Ra</th>
                  <th className="py-3 px-3">Muộn / Sớm</th>
                  <th className="py-3 px-3">Công / OT</th>
                  <th className="py-3 px-3">Trạng thái</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading ? (
                  <tr>
                    <td colSpan={8} className="py-6 text-center text-slate-500">
                      Đang tải dữ liệu...
                    </td>
                  </tr>
                ) : records.length === 0 ? (
                  <tr>
                    <td colSpan={8} className="py-6 text-center text-slate-500">
                      Chưa có bản ghi chấm công phù hợp bộ lọc.
                    </td>
                  </tr>
                ) : (
                  records.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50">
                      <td className="py-3 px-3 font-medium">{r.work_date}</td>
                      <td className="py-3 px-3">
                        <div className="font-medium text-slate-900">{r.full_name || r.email}</div>
                        <div className="text-xs text-slate-500">{r.email}</div>
                      </td>
                      <td className="py-3 px-3 text-xs text-slate-600">
                        {r.schedule_snapshot?.name || "-"}
                      </td>
                      <td className="py-3 px-3 font-mono text-xs">
                        {formatTimeOnly(r.check_in_local)}
                      </td>
                      <td className="py-3 px-3 font-mono text-xs">
                        {formatTimeOnly(r.check_out_local)}
                      </td>
                      <td className="py-3 px-3 text-xs">
                        {r.late_minutes > 0 && (
                          <span className="text-amber-700 mr-2">Muộn {r.late_minutes}p</span>
                        )}
                        {r.early_leave_minutes > 0 && (
                          <span className="text-orange-700">Sớm {r.early_leave_minutes}p</span>
                        )}
                        {r.late_minutes === 0 && r.early_leave_minutes === 0 && "-"}
                      </td>
                      <td className="py-3 px-3 text-xs">
                        {(r.worked_minutes / 60).toFixed(1)}h
                        {r.overtime_minutes > 0 ? ` (+${r.overtime_minutes}p OT)` : ""}
                      </td>
                      <td className="py-3 px-3">
                        <span
                          className={`px-2.5 py-1 text-xs font-semibold rounded-full border ${
                            STATUS_META[r.status]?.badgeClass || ""
                          }`}
                        >
                          {STATUS_META[r.status]?.label || r.status}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>

        {/* KHỐI 4: YÊU CẦU ĐIỀU CHỈNH CHẤM CÔNG & PHÊ DUYỆT */}
        <section id="attendance-corrections" className="attendance-section grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Form gửi giải trình */}
          <form
            onSubmit={handleSubmitCorrection}
            className="lg:col-span-5 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4"
          >
            <h2 className="text-lg font-bold text-slate-900">
              Gửi yêu cầu điều chỉnh / OT
            </h2>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Ngày làm việc
                </label>
                <input
                  type="date"
                  required
                  value={corrWorkDate}
                  onChange={(e) => setCorrWorkDate(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Loại yêu cầu
                </label>
                <select
                  value={corrType}
                  onChange={(e) =>
                    setCorrType(e.target.value as AttendanceCorrection["request_type"])
                  }
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                >
                  <option value="missing_checkin">Bổ sung Check-in</option>
                  <option value="missing_checkout">Bổ sung Check-out</option>
                  <option value="time_adjustment">Điều chỉnh giờ vào / ra</option>
                  <option value="overtime">Đăng ký tăng ca (OT)</option>
                </select>
              </div>
            </div>

            {(corrType === "missing_checkin" || corrType === "time_adjustment") && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Giờ vào đề xuất
                </label>
                <input
                  type="time"
                  required
                  value={corrCheckIn}
                  onChange={(e) => setCorrCheckIn(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                />
              </div>
            )}

            {(corrType === "missing_checkout" || corrType === "time_adjustment") && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Giờ ra đề xuất
                </label>
                <input
                  type="time"
                  required
                  value={corrCheckOut}
                  onChange={(e) => setCorrCheckOut(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                />
              </div>
            )}

            {corrType === "overtime" && (
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Số phút làm thêm (OT)
                </label>
                <input
                  type="number"
                  min={15}
                  step={15}
                  required
                  value={corrOtMinutes}
                  onChange={(e) => setCorrOtMinutes(Number(e.target.value))}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Lý do giải trình
              </label>
              <textarea
                rows={3}
                required
                minLength={5}
                value={corrReason}
                onChange={(e) => setCorrReason(e.target.value)}
                placeholder="Nhập lý do quên chấm công, gặp khách hàng hoặc tăng ca..."
                className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
              />
            </div>

            <button
              type="submit"
              className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
            >
              Gửi yêu cầu
            </button>
          </form>

          {/* Danh sách yêu cầu & Phê duyệt */}
          <div className="lg:col-span-7 bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
            <h2 className="text-lg font-bold text-slate-900">
              Danh sách yêu cầu điều chỉnh ({corrections.length})
            </h2>

            {corrections.length === 0 ? (
              <p className="text-sm text-slate-500">Chưa có yêu cầu điều chỉnh nào.</p>
            ) : (
              <div className="space-y-3 max-h-[420px] overflow-y-auto pr-1">
                {corrections.map((c) => (
                  <div
                    key={c.id}
                    className="p-4 rounded-xl border border-slate-200 flex flex-wrap items-start justify-between gap-3"
                  >
                    <div className="space-y-1 text-sm">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-900">
                          {c.user_full_name || c.user_email}
                        </span>
                        <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                          {REQUEST_TYPE_LABELS[c.request_type] || c.request_type}
                        </span>
                        <span
                          className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                            c.status === "approved"
                              ? "bg-emerald-100 text-emerald-800"
                              : c.status === "rejected"
                              ? "bg-rose-100 text-rose-800"
                              : "bg-amber-100 text-amber-800"
                          }`}
                        >
                          {c.status === "approved"
                            ? "Đã duyệt"
                            : c.status === "rejected"
                            ? "Từ chối"
                            : "Chờ duyệt"}
                        </span>
                      </div>
                      <div className="text-xs text-slate-600">
                        Ngày: <strong>{c.work_date}</strong>
                        {c.requested_check_in_local &&
                          ` • Vào: ${formatTimeOnly(c.requested_check_in_local)}`}
                        {c.requested_check_out_local &&
                          ` • Ra: ${formatTimeOnly(c.requested_check_out_local)}`}
                        {c.requested_overtime_minutes > 0 &&
                          ` • OT: ${c.requested_overtime_minutes} phút`}
                      </div>
                      <p className="text-xs text-slate-700">Lý do: {c.reason}</p>
                    </div>

                    {canApproveCorrections && c.status === "pending" && (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => handleReviewCorrection(c.id, "approve")}
                          className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                        >
                          Phê duyệt
                        </button>
                        <button
                          type="button"
                          onClick={() => handleReviewCorrection(c.id, "reject")}
                          className="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold"
                        >
                          Từ chối
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* KHỐI 5: QUẢN LÝ CA LÀM VIỆC & PHÂN CA (CHỈ OWNER / COMPANY ADMIN) */}
        {canManageSchedule && (
          <section id="attendance-shifts" className="attendance-section grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Tạo ca làm việc */}
            <form
              onSubmit={handleCreateSchedule}
              className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4"
            >
              <h2 className="text-lg font-bold text-slate-900">
                Quản lý ca làm việc
              </h2>

              <div className="grid grid-cols-2 gap-3">
                <input
                  type="text"
                  required
                  value={schCode}
                  onChange={(e) => setSchCode(e.target.value)}
                  placeholder="Mã ca (VD: CA-SANG)"
                  className="px-3 py-2 text-sm rounded-xl border border-slate-300"
                />
                <input
                  type="text"
                  required
                  value={schName}
                  onChange={(e) => setSchName(e.target.value)}
                  placeholder="Tên ca (VD: Ca Hành Chính)"
                  className="px-3 py-2 text-sm rounded-xl border border-slate-300"
                />
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Giờ bắt đầu</label>
                  <input
                    type="time"
                    required
                    value={schStart}
                    onChange={(e) => setSchStart(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Giờ kết thúc</label>
                  <input
                    type="time"
                    required
                    value={schEnd}
                    onChange={(e) => setSchEnd(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Cho phép muộn (phút)</label>
                  <input
                    type="number"
                    min={0}
                    value={schGraceLate}
                    onChange={(e) => setSchGraceLate(Number(e.target.value))}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                  />
                </div>
              </div>

              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={schIsDefault}
                  onChange={(e) => setSchIsDefault(e.target.checked)}
                />
                Đặt làm ca mặc định của công ty
              </label>

              <button
                type="submit"
                className="px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold"
              >
                Tạo ca làm việc
              </button>

              <div className="pt-2 border-t border-slate-100 space-y-1 text-xs text-slate-600">
                {schedules.map((s) => (
                  <div key={s.id} className="flex justify-between py-1">
                    <span>
                      <strong>[{s.code}]</strong> {s.name} ({s.start_time} - {s.end_time}, muộn ≤ {s.grace_late_minutes}p)
                    </span>
                    {s.is_default && (
                      <span className="text-indigo-600 font-semibold">Mặc định</span>
                    )}
                    <button
                      type="button"
                      onClick={() => handleToggleSchedule(s)}
                      className="px-2 py-1 rounded-lg border border-slate-300 text-slate-700"
                    >
                      {s.status === "active" ? "Ngừng sử dụng" : "Kích hoạt"}
                    </button>
                  </div>
                ))}
              </div>
            </form>

            {/* Phân ca cho nhân viên */}
            <form
              onSubmit={handleAssignShift}
              className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4"
            >
              <h2 className="text-lg font-bold text-slate-900">
                Phân ca cho nhân viên
              </h2>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Phân ca theo phòng ban</label>
                  <select
                    value={assignDepartmentId}
                    onChange={(e) => setAssignDepartmentId(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                  >
                    <option value="">-- Chọn cá nhân --</option>
                    {departments.map((dept) => (
                      <option key={dept.id} value={dept.id}>{dept.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Nhân viên</label>
                  <select
                    disabled={Boolean(assignDepartmentId)}
                    value={assignUserId}
                    onChange={(e) => setAssignUserId(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                  >
                    <option value="">-- Chọn nhân viên --</option>
                    {scopedEmployees.map((emp) => (
                      <option key={emp.user_id} value={emp.user_id}>
                        {emp.full_name || emp.email}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs text-slate-500 mb-1">Ca làm việc</label>
                  <select
                    required
                    value={assignScheduleId}
                    onChange={(e) => setAssignScheduleId(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                  >
                    <option value="">-- Chọn ca --</option>
                    {schedules.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.start_time} - {s.end_time})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-slate-500 mb-1">Áp dụng từ ngày</label>
                  <input
                    type="date"
                    required
                    value={assignFrom}
                    onChange={(e) => setAssignFrom(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                  />
                </div>
                <div>
                  <label className="block text-xs text-slate-500 mb-1">
                    Đến ngày (bỏ trống = vô thời hạn)
                  </label>
                  <input
                    type="date"
                    value={assignTo}
                    onChange={(e) => setAssignTo(e.target.value)}
                    className="w-full px-3 py-2 text-sm rounded-xl border border-slate-300"
                  />
                </div>
              </div>

              <button
                type="submit"
                className="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
              >
                Gán ca làm việc
              </button>

              <div className="pt-2 border-t border-slate-100 space-y-1 text-xs text-slate-600 max-h-40 overflow-y-auto">
                {assignments.map((a) => (
                  <div key={a.id} className="flex justify-between py-1">
                    <span>
                      <strong>{a.user_full_name}</strong> → {a.schedule_name}
                    </span>
                    <span>
                      {a.effective_from} → {a.effective_to || "Nay"}
                    </span>
                  </div>
                ))}
              </div>
            </form>

            {canManageSchedule && (
              <form onSubmit={handleCreateHoliday} className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
                <h2 className="text-lg font-bold text-slate-900">Quản lý ngày lễ và ngày nghỉ</h2>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <input type="date" required value={holidayDate} onChange={(e) => setHolidayDate(e.target.value)} />
                  <input type="text" required value={holidayName} onChange={(e) => setHolidayName(e.target.value)} placeholder="Tên ngày nghỉ" />
                  <button type="submit" className="px-4 py-2.5 rounded-xl bg-slate-900 text-white text-sm font-semibold">Thêm ngày nghỉ</button>
                </div>
                <div className="flex flex-wrap gap-2 text-xs">
                  {holidays.map((holiday) => (
                    <span key={holiday.id} className="px-3 py-2 rounded-lg border border-slate-200 bg-slate-50">
                      <strong>{holiday.date}</strong> - {holiday.name}
                    </span>
                  ))}
                  {holidays.length === 0 && <span className="text-slate-500">Chưa có ngày nghỉ.</span>}
                </div>
              </form>
            )}

            <form onSubmit={handleCreateShiftSwap} className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm space-y-4">
              <h2 className="text-lg font-bold text-slate-900">Yêu cầu đổi ca</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <select required value={swapTargetUserId} onChange={(e) => setSwapTargetUserId(e.target.value)}>
                  <option value="">-- Chọn nhân viên đổi ca --</option>
                  {scopedEmployees.filter((emp) => emp.user_id !== String(user?.id || "")).map((emp) => (
                    <option key={emp.user_id} value={emp.user_id}>{emp.full_name || emp.email}</option>
                  ))}
                </select>
                <input type="text" value={swapReason} onChange={(e) => setSwapReason(e.target.value)} placeholder="Lý do đổi ca" />
                <input type="date" required value={swapWorkDate} onChange={(e) => setSwapWorkDate(e.target.value)} />
                <input type="date" required value={swapTargetDate} onChange={(e) => setSwapTargetDate(e.target.value)} />
              </div>
              <button type="submit" className="px-4 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold">Gửi yêu cầu</button>
              <div className="space-y-2 text-xs">
                {shiftSwaps.map((swap) => (
                  <div key={swap.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3">
                    <span>{swap.work_date} ↔ {swap.target_work_date} — {swap.status}</span>
                    {canManageSchedule && swap.status === "pending" && (
                      <span className="flex gap-2">
                        <button type="button" onClick={() => handleReviewSwap(swap.id, "approve")} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white">Duyệt</button>
                        <button type="button" onClick={() => handleReviewSwap(swap.id, "reject")} className="px-3 py-1.5 rounded-lg bg-rose-600 text-white">Từ chối</button>
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </form>
          </section>
        )}
      </div>
    </div>
  );
}
import "./AttendancePage.css";