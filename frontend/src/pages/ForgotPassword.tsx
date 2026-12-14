import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Heart, Mail } from "lucide-react";

import { authService } from "../services/authService";

export default function ForgotPassword() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      await authService.forgotPassword(email);
      navigate("/reset-password", { replace: true, state: { email } });
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể gửi yêu cầu.");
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
          <h2>Quên mật khẩu</h2>
          <p>Nhập email để nhận mã đặt lại mật khẩu.</p>
        </div>
        <form onSubmit={handleSubmit}>
          <label>Email</label>
          <div className="auth-input"><Mail size={18} /><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></div>
          {error && <div className="auth-error">{error}</div>}
          <button className="auth-submit" type="submit" disabled={loading}>
            {loading ? "Đang gửi..." : "Gửi mã OTP"}
          </button>
        </form>
        <p className="auth-switch"><Link to="/login">Quay lại đăng nhập</Link></p>
      </section>
    </main>
  );
}
