import { useState } from "react";
import { Link } from "react-router-dom";
import "./Onboarding.css";

export default function PreviewPage() {
  const [checkedIn, setCheckedIn] = useState(false);
  const [checkedOut, setCheckedOut] = useState(false);
  const [toast, setToast] = useState("");
  const [claimed, setClaimed] = useState(false);

  function demoToast(message: string) {
    setToast(message);
    window.setTimeout(() => setToast(""), 2200);
  }

  return (
    <main className="preview-page">
      <div className="preview-banner">
        <span>👀 Bạn đang ở chế độ Xem trước — Đăng nhập để lưu tiến trình thật</span>
        <Link to="/login">Đăng nhập / Đăng ký để chơi thật</Link>
      </div>
      <header className="preview-header">
        <Link className="landing-brand" to="/"><span>🪶</span><strong>LIFEY</strong></Link>
        <Link className="preview-exit" to="/">Thoát demo</Link>
      </header>
      {toast && <div className="preview-toast">{toast}</div>}
      <div className="preview-layout">
        <aside>
          <section className="preview-card">
            <h3>🔥 Chuỗi demo</h3>
            <strong className="preview-streak">3 ngày</strong>
            <p>Đang ấm, đừng để nguội nha.</p>
          </section>
          <section className="preview-card">
            <h3>🎯 Mission hôm nay</h3>
            <div className="preview-mission">
              <div><strong>Chấm công đúng giờ</strong><small>+20 EXP · Sếp sẽ bớt soi</small></div>
              <button type="button" disabled={claimed} onClick={() => {
                setClaimed(true);
                demoToast("Đây là demo nha — mission thật sẽ lưu khi đăng nhập");
              }}>{claimed ? "Đã nhận" : "Nhận"}</button>
            </div>
          </section>
        </aside>
        <section className="preview-stage">
          <div className="preview-sky">
            <div className="preview-sun" />
            <div className="preview-cloud one" />
            <div className="preview-cloud two" />
            <div className="preview-bird">
              <div className="preview-wing left" /><div className="preview-body"><i /><b /></div><div className="preview-wing right" />
            </div>
            <div className="preview-ground" />
          </div>
          <div className="preview-name"><strong>Poco</strong><span>Cấp 4 · Chim non</span></div>
        </section>
        <aside>
          <section className="preview-card">
            <h3>⏱️ Chấm công hôm nay</h3>
            <div className="preview-punch">
              <span>Vào <strong>{checkedIn ? "08:32" : "--:--"}</strong></span>
              <span>Ra <strong>{checkedOut ? "17:31" : "--:--"}</strong></span>
            </div>
            <button type="button" onClick={() => {
              setCheckedIn(true);
              demoToast("Check-in demo nè — chim vui phết");
            }} disabled={checkedIn}>Check-in đi, chim đang đợi</button>
            <button type="button" className="preview-checkout" onClick={() => {
              setCheckedOut(true);
              demoToast("Check-out demo — đã an toàn về nhà");
            }} disabled={!checkedIn || checkedOut}>Check-out</button>
          </section>
          <section className="preview-card">
            <h3>⭐ Cấp độ & EXP</h3>
            <strong className="preview-exp">320 EXP</strong>
            <div className="preview-progress"><i /></div>
            <small>Còn 80 EXP nữa lên cấp, cố lên!</small>
          </section>
        </aside>
      </div>
    </main>
  );
}
