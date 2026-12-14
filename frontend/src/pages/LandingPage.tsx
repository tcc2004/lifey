import { Link } from "react-router-dom";
import { ArrowRight, Bird, Flame, Trophy, Users } from "lucide-react";
import "./Onboarding.css";

export default function LandingPage() {
  return (
    <main className="lifey-landing">
      <nav className="landing-nav">
        <Link className="landing-brand" to="/">
          <span>🪶</span>
          <strong>LIFEY</strong>
        </Link>
        <div>
          <Link className="landing-preview-link" to="/preview">Xem trước</Link>
          <Link className="landing-login" to="/login">Đăng nhập</Link>
        </div>
      </nav>

      <section className="landing-hero">
        <div className="landing-copy">
          <span className="landing-kicker">WORK & GROW, NHƯNG CÓ PET</span>
          <h1>Nuôi chim. Giữ chuỗi.<br /><em>Đừng để sếp hỏi “hôm nay làm gì?”</em></h1>
          <p>Làm việc, chấm công, nhận mission và nuôi chim cùng team. Công ty chăm chỉ, chim cũng vui.</p>
          <div className="landing-actions">
            <Link className="landing-primary" to="/register">Bắt đầu ngay <ArrowRight size={18} /></Link>
            <Link className="landing-secondary" to="/preview">Xem trước</Link>
          </div>
        </div>
        <div className="landing-pet" aria-label="Chim LIFEY vui vẻ">
          <div className="landing-sun" />
          <div className="landing-cloud cloud-one" />
          <div className="landing-cloud cloud-two" />
          <div className="landing-bird">
            <div className="landing-wing left" />
            <div className="landing-body"><i /><b /></div>
            <div className="landing-wing right" />
          </div>
          <div className="landing-ground" />
        </div>
      </section>

      <section className="landing-features">
        <article><span className="feature-icon yellow"><Flame /></span><h3>Chuỗi làm việc</h3><p>Đừng để chuỗi ấm nóng của bạn nguội nha. Check-in là đã giữ streak.</p></article>
        <article><span className="feature-icon purple"><Trophy /></span><h3>Mission + EXP</h3><p>Hoàn thành nhiệm vụ nhỏ, nhận EXP và lên cấp. Sếp không biết đâu, nhưng chim biết.</p></article>
        <article><span className="feature-icon green"><Users /></span><h3>Chim của cả team</h3><p>Tập thể cùng góp EXP để nuôi chú chim công ty. Tụi mình cùng bay.</p></article>
        <article><span className="feature-icon blue"><Bird /></span><h3>Nuôi pet cuộc sống</h3><p>Cho ăn, chơi, chăm sóc. Chim sống khỏe thì mood cả công ty cũng lên.</p></article>
      </section>

      <section className="landing-how">
        <div><small>01</small><h3>Check-in</h3><p>Chấm công trước, tránh chim đói sau.</p></div>
        <div><small>02</small><h3>Làm mission</h3><p>Làm đúng việc, nhận EXP không drama.</p></div>
        <div><small>03</small><h3>Nâng cấp</h3><p>Nuôi chim cá nhân và chim tập thể cùng nhau.</p></div>
      </section>

      <section className="landing-cta">
        <h2>Sẵn sàng bay hả?</h2>
        <p>Tạo tài khoản hoặc xem trước trước cũng được. Không ép nha.</p>
        <div className="landing-actions">
          <Link className="landing-primary" to="/register">Bắt đầu ngay <ArrowRight size={18} /></Link>
          <Link className="landing-secondary" to="/preview">Xem trước</Link>
        </div>
      </section>

      <footer className="landing-footer"><strong>LIFEY</strong><span>Work & Grow Together · Không ép làm thêm giờ</span></footer>
    </main>
  );
}
