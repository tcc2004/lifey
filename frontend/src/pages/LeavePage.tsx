import { useEffect, useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";
import { leaveService, type LeaveRequest, type LeaveType } from "../services/leaveService";
import { membershipService } from "../services/membershipService";

export default function LeavePage() {
  const { id: orgId } = useParams<{ id: string }>();
  const [types, setTypes] = useState<LeaveType[]>([]);
  const [requests, setRequests] = useState<LeaveRequest[]>([]);
  const [balance, setBalance] = useState<Record<string, number>>({});
  const [leaveTypeId, setLeaveTypeId] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [reason, setReason] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [role, setRole] = useState("employee");

  async function load() {
    if (!orgId) return;
    const [typeList, data, permData] = await Promise.all([
      leaveService.getTypes(orgId),
      leaveService.getRequests(orgId),
      membershipService.getPermissions(orgId).catch(() => ({ current_role: "employee" })),
    ]);
    setTypes(typeList);
    setRequests(data.requests);
    setBalance(data.balance);
    setRole((permData as any).current_role || "employee");
  }

  useEffect(() => {
    void load();
  }, [orgId]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await leaveService.createRequest(orgId, { leave_type_id: leaveTypeId, date_from: dateFrom, date_to: dateTo, reason });
      setMessage("Đã gửi đơn nghỉ phép.");
      setReason("");
      await load();
    } catch (err: any) {
      setError(err.response?.data?.message || "Gửi đơn thất bại.");
    }
  }

  async function cancel(requestId: string) {
    if (!orgId) return;
    await leaveService.cancel(orgId, requestId);
    await load();
  }

  async function review(requestId: string, decision: "approve" | "reject") {
    if (!orgId) return;
    setError("");
    setMessage("");
    try {
      await leaveService.review(orgId, requestId, decision);
      setMessage(decision === "approve" ? "Đã phê duyệt đơn." : "Đã từ chối đơn.");
      await load();
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể xử lý đơn.");
    }
  }

  return (
    <main style={{ maxWidth: 900, margin: "0 auto", padding: 24 }}>
      <h1>Quản lý nghỉ phép</h1>
      <p>Ngày phép còn lại: <strong>{String(balance.remaining_days ?? 12)}</strong></p>
      {error && <p style={{ color: "#dc2626" }}>{error}</p>}
      {message && <p style={{ color: "#059669" }}>{message}</p>}
      <form onSubmit={submit} style={{ display: "grid", gap: 12, maxWidth: 520, marginBottom: 24 }}>
        <select required value={leaveTypeId} onChange={(e) => setLeaveTypeId(e.target.value)}>
          <option value="">-- Chọn loại phép --</option>
          {types.map((type) => <option key={type.id} value={type.id}>{type.name}</option>)}
        </select>
        <input type="date" required value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        <input type="date" required value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
        <textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Lý do" />
        <button type="submit">Gửi đơn nghỉ phép</button>
      </form>
      <div style={{ display: "grid", gap: 8 }}>
        {requests.map((request) => (
          <div key={request.id} style={{ border: "1px solid #e2e8f0", borderRadius: 12, padding: 12 }}>
            <strong>{request.date_from} → {request.date_to}</strong> — {request.status}
            {request.status === "pending" && (
              <button type="button" style={{ marginLeft: 12 }} onClick={() => void cancel(request.id)}>Hủy đơn</button>
            )}
            {request.status === "pending" && role !== "employee" && (
              <>
                <button type="button" style={{ marginLeft: 12, background: "#059669", color: "#fff" }} onClick={() => void review(request.id, "approve")}>Duyệt</button>
                <button type="button" style={{ marginLeft: 6, background: "#e11d48", color: "#fff" }} onClick={() => void review(request.id, "reject")}>Từ chối</button>
              </>
            )}
          </div>
        ))}
        {requests.length === 0 && <p>Chưa có đơn nghỉ phép.</p>}
      </div>
    </main>
  );
}
