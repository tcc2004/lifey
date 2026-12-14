import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Heart, Lock, Mail } from "lucide-react";

import { authService } from "../services/authService";

export default function ResetPassword() {
  const location = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState((location.state as { email?: string } | null)?.email || "");
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    if (password !== confirmPassword) return setError("Mật khẩu xác nhận không trùng khớp.");
    if (password.length < 8) return setError("Mật khẩu phải có ít nhất 8 ký tự.");
    setLoading(true);
    try {
      await authService.resetPassword(email, otp, password);
      navigate("/login", { replace: true });
    } catch (err: any) {
      setError(err.response?.data?.message || "Đặt lại mật khẩu thất bại.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="auth-brand">
          <div className="auth-logo"><Heart fill="currentColor" size={27} /></div>
          <h1>LIFEY</h1>
        </div>
        <div className="auth-heading">
          <h2>Đặt lại mật khẩu</h2>
          <p>Nhập OTP và mật khẩu mới.</p>
        </div>
        <form onSubmit={handleSubmit}>
          <label>Email</label>
          <div className="auth-input"><Mail size={18} /><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></div>
          <label>Mã OTP</label>
          <div className="auth-input"><input inputMode="numeric" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))} required /></div>
          <label>Mật khẩu mới</label>
          <div className="auth-input"><Lock size={18} /><input type="password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} required /></div>
          <label>Xác nhận mật khẩu</label>
          <div className="auth-input"><Lock size={18} /><input type="password" minLength={8} value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} required /></div>
          {error && <div className="auth-error">{error}</div>}
          <button className="auth-submit" type="submit" disabled={loading}>{loading ? "Đang cập nhật..." : "Đặt lại mật khẩu"}</button>
        </form>
        <p className="auth-switch"><Link to="/login">Quay lại đăng nhập</Link></p>
      </section>
    </main>
  );
}
