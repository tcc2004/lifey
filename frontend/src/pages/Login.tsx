
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Heart, Lock, Mail } from "lucide-react";

import { useAuth } from "../context/AuthContext";

export default function Login() {
  const { login, googleLogin } = useAuth();
  const navigate = useNavigate();
  const googleButtonRef = useRef<HTMLDivElement>(null);
  const googleInitializedRef = useRef(false);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;
    if (!clientId || !googleButtonRef.current || googleInitializedRef.current) return;

    const scriptId = "google-identity-services";
    const renderButton = () => {
      const google = (window as any).google;
      if (!google) return;
      googleInitializedRef.current = true;
      google.accounts.id.initialize({
        client_id: clientId,
        callback: async (response: { credential: string }) => {
          setError("");
          setLoading(true);
          try {
            await googleLogin(response.credential);
            navigate("/home", { replace: true });
          } catch (err: any) {
            setError(err.response?.data?.message || "Đăng nhập Google thất bại.");
          } finally {
            setLoading(false);
          }
        },
      });
      google.accounts.id.renderButton(googleButtonRef.current, {
        theme: "outline",
        size: "large",
        width: 360,
        text: "signin_with",
        shape: "rectangular",
      });
    };

    if (document.getElementById(scriptId)) {
      renderButton();
      return;
    }
    const script = document.createElement("script");
    script.id = scriptId;
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.onload = renderButton;
    document.head.appendChild(script);
  }, [googleLogin, navigate]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();

    setError("");
    setLoading(true);

    try {
      await login(email, password);
      navigate("/home", { replace: true });
    } catch (err: any) {
      setError(
        err.response?.data?.message ||
        "Đăng nhập thất bại. Vui lòng thử lại."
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
          <h2>Chào mừng trở lại!</h2>
          <p>Đăng nhập để tiếp tục sử dụng LIFEY.</p>
        </div>

        <form onSubmit={handleSubmit}>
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
              placeholder="Nhập mật khẩu"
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
            {loading ? "Đang đăng nhập..." : "Đăng nhập"}
          </button>
        </form>

        <div className="auth-forgot">
          <Link to="/forgot-password">Quên mật khẩu?</Link>
        </div>

        <div className="auth-divider"><span>hoặc</span></div>
        <div className="google-button" ref={googleButtonRef} />

        <p className="auth-switch">
          Chưa có tài khoản?{" "}
          <Link to="/register">Đăng ký ngay</Link>
        </p>
      </section>
    </main>
  );
}
