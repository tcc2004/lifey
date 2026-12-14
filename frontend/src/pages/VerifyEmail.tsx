import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Heart, Mail } from "lucide-react";

import { authService } from "../services/authService";

export default function VerifyEmail() {
  const location = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState(
    (location.state as { email?: string } | null)?.email || ""
  );
  const [otp, setOtp] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const response = await authService.verifyEmail(email, otp);
      localStorage.setItem("lifey_access", response.tokens.access);
      localStorage.setItem("lifey_refresh", response.tokens.refresh);
      navigate("/home", { replace: true });
    } catch (err: any) {
      setError(err.response?.data?.message || "Xác minh thất bại.");
    } finally {
      setLoading(false);
    }
  };

  const resend = async () => {
    setError("");
    setMessage("");
    try {
      await authService.resendOtp(email);
      setMessage("Đã gửi lại mã OTP.");
    } catch (err: any) {
      setError(err.response?.data?.message || "Không thể gửi lại OTP.");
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
          <h2>Xác minh email</h2>
          <p>Nhập mã OTP đã gửi đến email của bạn.</p>
        </div>
        <form onSubmit={handleSubmit}>
          <label>Email</label>
          <div className="auth-input"><Mail size={18} /><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></div>
          <label>Mã OTP</label>
          <div className="auth-input"><input inputMode="numeric" maxLength={6} value={otp} onChange={(e) => setOtp(e.target.value.replace(/\D/g, ""))} placeholder="6 chữ số" required /></div>
          {error && <div className="auth-error">{error}</div>}
          {message && <div className="auth-message">{message}</div>}
          <button className="auth-submit" type="submit" disabled={loading}>
            {loading ? "Đang xác minh..." : "Xác minh"}
          </button>
        </form>
        <button className="auth-link-button" type="button" onClick={resend}>Gửi lại OTP</button>
        <p className="auth-switch"><Link to="/login">Quay lại đăng nhập</Link></p>
      </section>
    </main>
  );
}
