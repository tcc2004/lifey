import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { authService } from "../services/authService";
import ConfirmDialog from "../components/ConfirmDialog";

export default function SettingsPage() {
  const { logout, user } = useAuth();
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [logoutOpen, setLogoutOpen] = useState(false);
  const [logoutLoading, setLogoutLoading] = useState(false);

  async function changePassword(event: FormEvent) {
    event.preventDefault();
    try {
      await authService.changePassword(oldPassword, newPassword);
      setMessage("Đổi mật khẩu xong. Chim yên tâm.");
      setOldPassword("");
      setNewPassword("");
    } catch (err: any) {
      setMessage(err.response?.data?.message || "Đổi mật khẩu không thành công.");
    }
  }

  async function confirmLogout() {
    if (logoutLoading) return;
    setLogoutLoading(true);
    try {
      await logout();
      setLogoutOpen(false);
      window.location.assign("/");
    } finally {
      setLogoutLoading(false);
    }
  }

  return (
    <main className="app-subpage">
      <header className="app-subpage-header"><Link to="/home">← LIFEY Hub</Link><h1>Cài đặt</h1></header>
      <section className="app-subpage-card">
        {user?.auth_provider !== "google" && (
          <form onSubmit={changePassword}>
            <h2>Đổi mật khẩu</h2>
            <input type="password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} placeholder="Mật khẩu cũ" required />
            <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="Mật khẩu mới tối thiểu 8 ký tự" minLength={8} required />
            <button type="submit">Cập nhật mật khẩu</button>
          </form>
        )}
        <button className="logout-danger" type="button" onClick={() => setLogoutOpen(true)}>Thoát (tạm biệt chim một chút)</button>
        {message && <p className="app-subpage-message">{message}</p>}
      </section>
      <ConfirmDialog
        open={logoutOpen}
        title="Đăng xuất khỏi LIFEY?"
        message="Bạn có chắc chắn muốn đăng xuất khỏi LIFEY?"
        confirmLabel="Đăng xuất"
        cancelLabel="Hủy"
        danger
        loading={logoutLoading}
        onCancel={() => setLogoutOpen(false)}
        onConfirm={() => void confirmLogout()}
      />
    </main>
  );
}
