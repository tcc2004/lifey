
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Heart, Lock, Mail, User } from "lucide-react";

import { useAuth } from "../context/AuthContext";

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");

    if (password !== confirmPassword) {
      setError("Mật khẩu xác nhận không trùng khớp.");
      return;
    }

    if (password.length < 8) {
      setError("Mật khẩu phải có ít nhất 8 ký tự.");
      return;
    }

    setLoading(true);

    try {
      await register(email, password, fullName);
      navigate("/login", {
        replace: true,
        state: { message: "Tạo tài khoản thành công. Đăng nhập luôn nha." },
      });
    } catch (err: any) {
      setError(
        err.response?.data?.message ||
        "Đăng ký thất bại. Vui lòng thử lại."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="auth-brand">
          <div className="auth-logo">
            <Heart fill="currentColor" size={27} />
          </div>

          <h1>LIFEY</h1>
          <p>Work & Grow Together</p>
        </div>

        <div className="auth-heading">
          <h2>Tạo tài khoản LIFEY</h2>
          <p>Bắt đầu hành trình làm việc tích cực.</p>
        </div>

        <form onSubmit={handleSubmit}>
          <label>Họ và tên</label>

          <div className="auth-input">
            <User size={18} />
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Nguyễn Văn A"
              minLength={2}
              required
            />
          </div>

          <label>Email</label>

          <div className="auth-input">
            <Mail size={18} />
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              required
            />
          </div>

          <label>Mật khẩu</label>

          <div className="auth-input">
            <Lock size={18} />
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Ít nhất 8 ký tự"
              minLength={8}
              required
            />
          </div>

          <label>Xác nhận mật khẩu</label>

          <div className="auth-input">
            <Lock size={18} />
            <input
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Nhập lại mật khẩu"
              minLength={8}
              required
            />
          </div>

          {error && (
            <div className="auth-error">{error}</div>
          )}

          <button
            className="auth-submit"
            type="submit"
            disabled={loading}
          >
            {loading ? "Đang tạo tài khoản..." : "Tạo tài khoản"}
          </button>
        </form>

        <p className="auth-switch">
          Đã có tài khoản?{" "}
          <Link to="/login">Đăng nhập</Link>
        </p>
      </section>
    </main>
  );
}
