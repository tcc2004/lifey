import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { useAuth } from "../context/AuthContext";
import { authService } from "../services/authService";

function avatarUrl(path: string) {
  if (!path) return "";
  if (/^https?:\/\//i.test(path)) return path;
  return `http://127.0.0.1:8000${path}`;
}

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const inputRef = useRef<HTMLInputElement>(null);
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [avatar, setAvatar] = useState("");
  const [preview, setPreview] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    authService.getProfile().then((res) => {
      setFullName(res.user.full_name || "");
      setPhone(res.user.phone || "");
      setAvatar(res.user.avatar || "");
    }).catch(() => setError("Không thể tải hồ sơ."));
  }, []);

  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  async function save(event: FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    try {
      const res = await authService.updateProfile({ full_name: fullName, phone });
      setFullName(res.user.full_name);
      setPhone(res.user.phone || "");
      await refreshUser();
      setMessage("Hồ sơ đã được lưu thành công.");
    } catch (err: any) {
      setError(err.response?.data?.message || "Lưu hồ sơ thất bại.");
    }
  }

  function chooseAvatar(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Chỉ hỗ trợ ảnh JPG, PNG hoặc WEBP.");
      return;
    }
    if (file.size > 3 * 1024 * 1024) {
      setError("Ảnh avatar phải nhỏ hơn 3 MB.");
      return;
    }
    setError("");
    setPreview(URL.createObjectURL(file));
  }

  async function uploadAvatar() {
    const file = inputRef.current?.files?.[0];
    if (!file) return;
    setUploading(true);
    setError("");
    setMessage("");
    try {
      const res = await authService.uploadAvatar(file);
      setAvatar(res.avatar);
      setPreview("");
      await refreshUser();
      if (inputRef.current) inputRef.current.value = "";
      await refreshUser();
      setMessage("Cập nhật avatar thành công.");
    } catch (err: any) {
      setError(err.response?.data?.message || "Tải ảnh thất bại.");
    } finally {
      setUploading(false);
    }
  }

  async function removeAvatar() {
    setUploading(true);
    setError("");
    try {
      const res = await authService.deleteAvatar();
      setAvatar(res.avatar);
      setPreview("");
      setMessage("Đã đặt lại avatar mặc định.");
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể xóa avatar.");
    } finally {
      setUploading(false);
    }
  }

  return (
    <main className="app-subpage profile-page">
      <header className="app-subpage-header">
        <div>
          <span className="profile-eyebrow">TÀI KHOẢN CÁ NHÂN</span>
          <h1>Hồ sơ của bạn</h1>
        </div>
      </header>

      {error && <div className="profile-alert error">{error}</div>}
      {message && <div className="profile-alert success">{message}</div>}

      <section className="profile-layout-card">
        <div className="profile-avatar-column">
          <div className="profile-avatar-large">
            {preview ? <img src={preview} alt="Xem trước avatar" /> : avatar ? <img src={avatarUrl(avatar)} alt="Avatar" /> : <span>{fullName?.slice(0, 1) || "L"}</span>}
          </div>
          <input ref={inputRef} type="file" accept="image/jpeg,image/png,image/webp" onChange={chooseAvatar} hidden />
          <button type="button" onClick={() => inputRef.current?.click()} disabled={uploading}>Chọn ảnh</button>
          {preview ? (
            <button type="button" className="profile-secondary-button" onClick={() => void uploadAvatar()} disabled={uploading}>
              {uploading ? "Đang tải..." : "Lưu ảnh"}
            </button>
          ) : avatar ? (
            <button type="button" className="profile-secondary-button" onClick={() => void removeAvatar()} disabled={uploading}>Đặt mặc định</button>
          ) : null}
          <small>JPG, PNG hoặc WEBP · tối đa 3 MB</small>
        </div>

        <form className="profile-details-form" onSubmit={save}>
          <div className="profile-field">
            <label>Họ và tên</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} minLength={2} maxLength={100} required />
          </div>
          <div className="profile-field">
            <label>Email</label>
            <input value={user?.email || ""} disabled />
          </div>
          <div className="profile-field">
            <label>Số điện thoại</label>
            <input value={phone} onChange={(e) => setPhone(e.target.value)} maxLength={20} placeholder="Chưa cập nhật" />
          </div>
          <div className="profile-field">
            <label>Trạng thái tài khoản</label>
            <input value={user?.is_verified ? "Đã xác thực email" : "Đang hoạt động"} disabled />
          </div>
          <button type="submit" className="profile-save-button">Lưu thay đổi</button>
        </form>
      </section>
    </main>
  );
}
