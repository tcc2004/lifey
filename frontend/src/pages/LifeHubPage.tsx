import { useEffect, useMemo, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useParams } from "react-router-dom";
import type { AttendanceRecord } from "../types/attendance";
import { attendanceService } from "../services/attendanceService";
import { gamificationService, type PersonalBird } from "../services/gamificationService";
import { gamificationPlatformService, type GamificationMission } from "../services/gamificationPlatformService";
import { organizationService } from "../services/organizationService";
import "./LifeHub.css";

function todayStr() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

export default function LifeHubPage() {
  const { id: orgId } = useParams<{ id: string }>();
  const [effectiveOrgId, setEffectiveOrgId] = useState(orgId || "");
  const [bird, setBird] = useState<PersonalBird | null>(null);
  const [companyBird, setCompanyBird] = useState<any>(null);
  const [todayRecord, setTodayRecord] = useState<AttendanceRecord | null>(null);
  const [streak, setStreak] = useState(0);
  const [expHistory, setExpHistory] = useState<any[]>([]);
  const [missions, setMissions] = useState<GamificationMission[]>([]);
  const [aiPrompt, setAiPrompt] = useState("");
  const [birdName, setBirdName] = useState("");
  const [species, setSpecies] = useState("sparrow");
  const [companyName, setCompanyName] = useState("");
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [renameOpen, setRenameOpen] = useState(false);
  const [birdRename, setBirdRename] = useState("");
  const [chatMessages, setChatMessages] = useState<Array<{ role: "user" | "assistant"; content: string }>>([]);
  const [chatLoading, setChatLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);

  async function load(targetOverride?: string) {
    const targetOrgId = targetOverride || orgId || effectiveOrgId;
    if (!targetOrgId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [personal, state, company, calendar] = await Promise.all([
        gamificationService.getBird(),
        gamificationPlatformService.getState(),
        gamificationPlatformService.getCompanyBird(targetOrgId),
        attendanceService.getCalendar(targetOrgId, todayStr().slice(0, 7)),
      ]);
      setBird(personal);
      setStreak(state.streak?.current || 0);
      setExpHistory(state.exp_history || []);
      setMissions(state.missions || []);
      setCompanyBird(company);
      setTodayRecord(calendar.days[todayStr()] || null);
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể tải dữ liệu LIFEY.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (orgId) {
      setEffectiveOrgId(orgId);
      void load();
      return;
    }
    organizationService.getOrganizations().then((data) => {
      const first = data.organizations?.[0];
      if (first?.id) {
        setEffectiveOrgId(first.id);
        void load(first.id);
      }
      setLoading(false);
    }).catch(() => setLoading(false));
  }, [orgId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [chatMessages, chatLoading]);

  const levelProgress = useMemo(() => {
    const exp = bird?.exp || 0;
    return exp % 100;
  }, [bird]);

  async function createBird(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      setBird(await gamificationService.createBird({ name: birdName, species }));
      setMessage("Chim của bạn đã vào thế giới LIFEY!");
      await load();
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể tạo chim.");
    }
  }

  async function interact(action: "feed" | "play" | "care") {
    setActionLoading(action);
    setError("");
    setMessage("");
    try {
      setBird(await gamificationService.interact(action));
      setMessage(action === "feed" ? "Chim đã ăn ngon!" : action === "play" ? "Chim đang vui vẻ!" : "Chim đã được chăm sóc!");
      await load();
    } catch (err: any) {
      setError(err.response?.data?.message || "Tương tác thất bại.");
    } finally {
      setActionLoading("");
    }
  }

  async function punch(type: "in" | "out") {
    const targetOrgId = orgId || effectiveOrgId;
    if (!targetOrgId) {
      setError("Chưa có tổ chức để chấm công. Tạo hoặc tham gia tổ chức nha.");
      return;
    }
    setActionLoading(type);
    setError("");
    setMessage("");
    try {
      const record = type === "in"
        ? await attendanceService.checkIn(targetOrgId)
        : await attendanceService.checkOut(targetOrgId);
      setTodayRecord(record);
      setMessage(type === "in" ? "Check-in thành công — chuỗi của bạn tiếp tục!" : "Check-out thành công — đã lưu dữ liệu công.");
      await load();
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể chấm công.");
    } finally {
      setActionLoading("");
    }
  }

  async function createCompanyBird(event: FormEvent) {
    event.preventDefault();
    const targetOrgId = orgId || effectiveOrgId;
    if (!targetOrgId) return;
    try {
      setCompanyBird(await gamificationPlatformService.createCompanyBird(targetOrgId, companyName));
      setMessage("Chim tập thể đã được khởi tạo!");
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể tạo chim công ty.");
    }
  }

  async function claimMission(id: string) {
    try {
      const result = await gamificationPlatformService.claimMission(id);
      setMessage(`Đã nhận ${result.reward_exp} EXP.`);
      await load();
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể nhận thưởng.");
    }
  }

  async function saveBirdName(event: FormEvent) {
    event.preventDefault();
    const name = birdRename.trim();
    if (name.length < 2 || name.length > 24) {
      setError("Tên chim phải từ 2 đến 24 ký tự.");
      return;
    }
    setError("");
    try {
      setBird(await gamificationService.updateName(name));
      setRenameOpen(false);
      setMessage("Đã đổi tên chim — kiểu mới, vibe mới.");
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể đổi tên chim.");
    }
  }

  async function handleAskAi(event: FormEvent) {
    event.preventDefault();
    if (!aiPrompt.trim()) return;
    const prompt = aiPrompt.trim();
    setAiPrompt("");
    setChatMessages((current) => [...current, { role: "user", content: prompt }]);
    setChatLoading(true);
    try {
      const answer = await gamificationPlatformService.askAi(prompt);
      setChatMessages((current) => [...current, { role: "assistant", content: answer }]);
    } catch (err: any) {
      const failed = err.response?.data?.message || "AI không thể trả lời.";
      setChatMessages((current) => [...current, { role: "assistant", content: failed }]);
    } finally {
      setChatLoading(false);
    }
  }

  return (
    <main className="life-hub">
      <div className="life-sky" />

      {loading ? (
        <div className="life-loading">Đang mở thế giới LIFEY...</div>
      ) : (
        <div className="life-layout">
          <aside className="life-left">
            <section className="life-card streak-card">
              <div className="life-card-title"><span>🔥</span><strong>Chuỗi đang cháy</strong></div>
              <div className="streak-number">{streak}<small>{streak === 1 ? "ngày — đang ấm, đừng để nguội nha" : "ngày — đang ấm, đừng để nguội nha"}</small></div>
              <div className="streak-dots">{[0, 1, 2, 3, 4, 5, 6].map((day) => (
                <span key={day} className={day < Math.min(streak, 7) ? "active" : ""}>{day + 1}</span>
              ))}</div>
            </section>

            <section className="life-card">
              <div className="life-card-title"><span>🎯</span><strong>Nhiệm vụ hôm nay</strong></div>
              {missions.length === 0 ? (
                <p className="life-empty">Hôm nay trời yên ả, không có nhiệm vụ nào cả 😌</p>
              ) : missions.slice(0, 4).map((mission) => (
                <div className="mission-row" key={mission.id}>
                  <div><strong>{mission.title}</strong><small>+{mission.reward_exp} EXP — làm lẹ lấy vibe</small></div>
                  <button type="button" onClick={() => void claimMission(mission.id)}>Nhận</button>
                </div>
              ))}
            </section>

            <section className="life-card ai-card">
              <div className="life-card-title"><span>✨</span><strong>Trợ lý LIFEY</strong></div>
              <div className="life-chat-messages" aria-live="polite">
                {chatMessages.length === 0 && <p className="life-chat-empty">Hỏi về chim, EXP, chuỗi hoặc chấm công của bạn nha.</p>}
                {chatMessages.map((message, index) => (
                  <div key={`${message.role}-${index}`} className={`life-chat-message ${message.role}`}>
                    {message.content}
                  </div>
                ))}
                {chatLoading && <div className="life-chat-message assistant">LIFEY đang suy nghĩ…</div>}
                <div ref={chatEndRef} />
              </div>
              <form onSubmit={handleAskAi} className="life-chat-form">
                <textarea
                  value={aiPrompt}
                  onChange={(event) => setAiPrompt(event.target.value)}
                  onKeyDown={(event: KeyboardEvent<HTMLTextAreaElement>) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      event.currentTarget.form?.requestSubmit();
                    }
                  }}
                  placeholder="Hỏi LIFEY..."
                  rows={2}
                />
                <button type="submit" disabled={chatLoading || !aiPrompt.trim()}>{chatLoading ? "..." : "Gửi"}</button>
              </form>
            </section>
          </aside>

          <section className="life-stage">
            {error && <div className="life-alert error">{error}</div>}
            {message && <div className="life-alert success">{message}</div>}

            <div className="life-bird-zone">
              <div className="life-cloud cloud-a" />
              <div className="life-cloud cloud-b" />
              {!bird ? (
                <form className="life-create-bird" onSubmit={createBird}>
                  <div className="life-egg">🥚</div>
                  <h2>Chào mừng người nuôi mới</h2>
                  <p>Đặt tên và chọn giống chim để bắt đầu hành trình.</p>
                  <input value={birdName} onChange={(event) => setBirdName(event.target.value)} placeholder="Tên chim" minLength={2} required />
                  <select value={species} onChange={(event) => setSpecies(event.target.value)}>
                    <option value="sparrow">Chim sẻ</option>
                    <option value="parrot">Vẹt sắc màu</option>
                    <option value="owl">Cú đêm</option>
                    <option value="phoenix">Phượng hoàng</option>
                  </select>
                  <button type="submit">Nở trứng</button>
                </form>
              ) : (
                <>
                  <div className="life-sun" />
                  <div className={`life-bird stage-${bird.stage}`}>
                    <div className="bird-wing wing-left" />
                    <div className="bird-body"><div className="bird-eye" /><div className="bird-beak" /></div>
                    <div className="bird-wing wing-right" />
                    <div className="bird-feet"><i /><i /></div>
                  </div>
                  <div className="life-bird-name">
                    <strong>{bird.name}</strong>
                    <span>{bird.stage === "egg" ? "Trứng" : bird.stage === "chick" ? "Chim non" : bird.stage === "adult" ? "Trưởng thành" : "Huyền thoại"}</span>
                    <button type="button" onClick={() => { setBirdRename(bird.name); setRenameOpen(true); }}>Đổi tên</button>
                  </div>
                </>
              )}
              <div className="life-ground"><span /><span /><span /><span /><span /></div>
            </div>

            {bird && (
              <div className="life-action-bar">
                <button type="button" onClick={() => void interact("feed")} disabled={Boolean(actionLoading)}>
                  <span>🌾</span><strong>Cho ăn</strong>
                </button>
                <button type="button" onClick={() => void interact("play")} disabled={Boolean(actionLoading)}>
                  <span>🎾</span><strong>Chơi</strong>
                </button>
                <button type="button" onClick={() => void interact("care")} disabled={Boolean(actionLoading)}>
                  <span>💚</span><strong>Chăm sóc</strong>
                </button>
              </div>
            )}
          </section>

          <aside className="life-right">
            <section className="life-card punch-card">
              <div className="life-card-title"><span>⏱️</span><strong>Chấm công hôm nay</strong></div>
              {!todayRecord?.check_in_at_utc && (
                <p className="life-empty">Chim đang đói vì bạn chưa check-in…</p>
              )}
              <div className="punch-status">
                <span className={todayRecord?.check_in_at_utc ? "done" : ""}>Vào<br /><strong>{todayRecord?.check_in_local?.slice(11, 16) || "--:--"}</strong></span>
                <i />
                <span className={todayRecord?.check_out_at_utc ? "done" : ""}>Ra<br /><strong>{todayRecord?.check_out_local?.slice(11, 16) || "--:--"}</strong></span>
              </div>
              <div className="punch-buttons">
                <button type="button" onClick={() => void punch("in")} disabled={Boolean(todayRecord?.check_in_at_utc) || Boolean(actionLoading)}>
                  Check-in đi, chim đang đợi
                </button>
                <button type="button" onClick={() => void punch("out")} disabled={!todayRecord?.check_in_at_utc || Boolean(todayRecord?.check_out_at_utc) || Boolean(actionLoading)}>
                  Check-out
                </button>
              </div>
            </section>

            {bird && (
              <section className="life-card level-card">
                <div className="life-card-title"><span>⭐</span><strong>Cấp độ {bird.level}</strong></div>
                <div className="exp-value">{bird.exp} EXP</div>
                <div className="exp-progress"><i style={{ width: `${levelProgress}%` }} /></div>
                <small>{100 - levelProgress} EXP đến cấp tiếp theo</small>
              </section>
            )}

            <section className="life-card company-card">
              <div className="life-card-title"><span>🏰</span><strong>Chim tập thể</strong></div>
              {companyBird ? (
                <>
                  <div className="company-bird-icon">🐦</div>
                  <strong>{companyBird.name}</strong>
                  <div className="company-exp">{companyBird.exp} EXP · Cấp {companyBird.level}</div>
                </>
              ) : (
                <form onSubmit={createCompanyBird}>
                  <input value={companyName} onChange={(event) => setCompanyName(event.target.value)} placeholder="Tên chim công ty" required />
                  <button type="submit">Khởi tạo</button>
                </form>
              )}
            </section>

            {expHistory.length > 0 && (
              <section className="life-card history-card">
                <div className="life-card-title"><span>📜</span><strong>Nhật ký EXP</strong></div>
                {expHistory.slice(0, 4).map((item) => (
                  <div key={item.id}><span>{item.event_type}</span><strong>+{item.amount}</strong></div>
                ))}
              </section>
            )}
          </aside>
        </div>
      )}
      {renameOpen && (
        <div className="lifey-confirm-backdrop" role="presentation" onMouseDown={(event) => {
          if (event.target === event.currentTarget) setRenameOpen(false);
        }}>
          <form className="lifey-confirm-dialog life-rename-dialog" onSubmit={saveBirdName}>
            <h2>Đổi tên chim</h2>
            <p>Tên mới sẽ lưu vào hồ sơ chim và giữ nguyên sau khi tải lại.</p>
            <input value={birdRename} onChange={(event) => setBirdRename(event.target.value)} maxLength={24} minLength={2} required />
            <div className="lifey-confirm-actions">
              <button type="button" className="lifey-confirm-cancel" onClick={() => setRenameOpen(false)}>Hủy</button>
              <button type="submit" className="lifey-confirm-primary">Lưu tên</button>
            </div>
          </form>
        </div>
      )}
    </main>
  );
}
