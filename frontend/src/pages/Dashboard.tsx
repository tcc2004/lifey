
import { BriefcaseBusiness, Building2, Heart, LogOut, UserRound } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "../context/AuthContext";
import { authService } from "../services/authService";

import { Link } from "react-router-dom";

export default function Dashboard() {
  const { user, logout } = useAuth();
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordMessage, setPasswordMessage] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [profileMessage, setProfileMessage] = useState("");

  useEffect(() => {
    authService.getProfile().then((response) => {
      setFullName(response.user.full_name || "");
      setPhone(response.user.phone || "");
    }).catch(() => undefined);
  }, []);

  const handleLogout = async () => {
    await logout();
  };

  const handleChangePassword = async (event: FormEvent) => {
    event.preventDefault();
    setPasswordMessage("");
    try {
      await authService.changePassword(oldPassword, newPassword);
      setPasswordMessage("Đổi mật khẩu thành công. Vui lòng đăng nhập lại.");
      setOldPassword("");
      setNewPassword("");
    } catch (err: any) {
      setPasswordMessage(err.response?.data?.message || "Đổi mật khẩu thất bại.");
    }
  };

  const handleUpdateProfile = async (event: FormEvent) => {
    event.preventDefault();
    setProfileMessage("");
    try {
      await authService.updateProfile({ full_name: fullName, phone });
      setProfileMessage("Cập nhật hồ sơ thành công.");
    } catch (err: any) {
      setProfileMessage(err.response?.data?.message || "Cập nhật hồ sơ thất bại.");
    }
  };


  return (
    <main className="dashboard-page">
      <header className="dashboard-header">
        <div className="dashboard-brand">
          <Heart fill="currentColor" />
          <strong>LIFEY</strong>
        </div>

        <button
          className="logout-button"
          onClick={() => void handleLogout()}
        >
          <LogOut size={17} />
          Đăng xuất
        </button>
      </header>

      <section className="dashboard-welcome">
        <span className="dashboard-eyebrow">
          PERSONAL WORKSPACE
        </span>

        <h1>Xin chào, {user?.full_name || "bạn"}!</h1>

        <p>
          Chào mừng anh quay trở lại với hệ thống LIFEY.
        </p>
      </section>

      <section className="profile-card">
        <div className="profile-icon">
          <UserRound size={28} />
        </div>
        <form className="profile-form" onSubmit={handleUpdateProfile}>
          <h3>Thông tin cá nhân</h3>
          <span>{user?.email}</span>
          <input value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Họ và tên" minLength={2} required />
          <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Số điện thoại" maxLength={20} />
          <button type="submit">Cập nhật hồ sơ</button>
          {profileMessage && <p>{profileMessage}</p>}
        </form>
      </section>

      <section className="organization-card">
        <h3>Không gian làm việc</h3>
        <div className="workspace-switcher">
          <Link to="/dashboard" className="workspace-switch-card">
            <BriefcaseBusiness size={20} />
            <div>
              <strong>Personal Workspace</strong>
              <span>Thông tin cá nhân, cài đặt và dữ liệu riêng</span>
            </div>
          </Link>
          <Link to="/organizations" className="workspace-switch-card">
            <Building2 size={20} />
            <div>
              <strong>Company Workspace</strong>
              <span>Tổ chức, chấm công và quản lý nhân sự</span>
            </div>
          </Link>
        </div>
        </section>

      <section className="profile-card">
        <div className="profile-icon"><Heart size={28} /></div>
        <div className="profile-form">
          <h3>Thế giới chim LIFEY</h3>
          <span>Nuôi chim, duy trì chuỗi và chấm công trong cùng một không gian.</span>
          <Link to="/organizations">
            <button type="button">Mở LIFEY World</button>
          </Link>
        </div>
      </section>

      {user?.auth_provider !== "google" && (
        <section className="change-password-card">
          <h3>Đổi mật khẩu</h3>
          <form onSubmit={handleChangePassword}>
            <input type="password" value={oldPassword} onChange={(e) => setOldPassword(e.target.value)} placeholder="Mật khẩu hiện tại" required />
            <input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="Mật khẩu mới" minLength={8} required />
            <button type="submit">Cập nhật mật khẩu</button>
          </form>
          {passwordMessage && <p>{passwordMessage}</p>}
        </section>
      )}

      <section className="coming-soon">
        <Heart size={35} />
        <h2>Hành trình LIFEY sắp bắt đầu</h2>
        <p>
          Các tính năng Workspace, chấm công và thú cưng
          sẽ được phát triển trong những giai đoạn tiếp theo.
        </p>
      </section>
    </main>
  );
}
