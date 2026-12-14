import { useEffect, useState } from "react";
import { gamificationPlatformService } from "../services/gamificationPlatformService";
import "./Notifications.css";

interface NotificationItem {
  id: string;
  kind: string;
  title: string;
  content: string;
  is_read: boolean;
  created_at: string;
}

const KIND_LABELS: Record<string, string> = {
  exp: "EXP",
  attendance: "Chấm công",
  leave: "Nghỉ phép",
  invitation: "Lời mời",
  shift: "Ca làm",
  mission: "Nhiệm vụ",
  bird: "Chim",
};

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      setItems(await gamificationPlatformService.getNotifications());
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể tải thông báo.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function markRead(id?: string) {
    try {
      await gamificationPlatformService.markNotificationsRead(id);
      await load();
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể cập nhật thông báo.");
    }
  }

  const unreadCount = items.filter((item) => !item.is_read).length;

  return (
    <main className="notifications-page">
      <header className="notifications-header">
        <div>
          <span>TRUNG TÂM TIN TỨC</span>
          <h1>Thông báo</h1>
          <p>{unreadCount ? `${unreadCount} tin chưa xem — đừng để chim nóng ruột nha.` : "Bạn đã xem hết rồi. Thảnh thơi!"}</p>
        </div>
        <button type="button" onClick={() => void markRead()} disabled={unreadCount === 0}>
          Đánh dấu đã đọc hết
        </button>
      </header>

      {error && <div className="notifications-alert error">{error}</div>}
      {loading ? (
        <div className="notifications-loading">Đang gom tin vui…</div>
      ) : items.length === 0 ? (
        <div className="notifications-empty">
          <span>🕊️</span>
          <h2>Chưa có tin gì — yên ả quá!</h2>
          <p>Nhiệm vụ, chấm công, lời mời và EXP sẽ xuất hiện ở đây.</p>
        </div>
      ) : (
        <section className="notifications-list">
          {items.map((item) => (
            <article className={item.is_read ? "read" : "unread"} key={item.id}>
              <div className="notifications-kind">{KIND_LABELS[item.kind] || item.kind}</div>
              <div className="notifications-copy">
                <h2>{item.title}</h2>
                <p>{item.content}</p>
                <time>{item.created_at ? new Date(item.created_at).toLocaleString("vi-VN") : ""}</time>
              </div>
              {!item.is_read && (
                <button type="button" onClick={() => void markRead(item.id)}>
                  Đã đọc
                </button>
              )}
            </article>
          ))}
        </section>
      )}
    </main>
  );
}
