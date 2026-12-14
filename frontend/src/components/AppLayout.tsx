import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Bell,
  Building2,
  CalendarDays,
  ChevronDown,
  ClipboardCheck,
  Home,
  LogOut,
  Menu,
  Settings,
  UserRound,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { organizationService } from "../services/organizationService";
import { gamificationPlatformService } from "../services/gamificationPlatformService";
import type { Organization } from "../types/organization";
import "./AppLayout.css";
import ConfirmDialog from "./ConfirmDialog";

interface AppLayoutProps {
  children: ReactNode;
}

function userAvatarUrl(path?: string) {
  if (!path) return "";
  return /^https?:\/\//i.test(path) ? path : `http://127.0.0.1:8000${path}`;
}

export default function AppLayout({ children }: AppLayoutProps) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [orgMenuOpen, setOrgMenuOpen] = useState(false);
  const [unreadNotifications, setUnreadNotifications] = useState(0);
  const [logoutOpen, setLogoutOpen] = useState(false);
  const [logoutLoading, setLogoutLoading] = useState(false);

  useEffect(() => {
    organizationService.getOrganizations()
      .then((data) => setOrganizations(data.organizations || []))
      .catch(() => setOrganizations([]));
    gamificationPlatformService.getNotifications()
      .then((items) => setUnreadNotifications(items.filter((item: { is_read: boolean }) => !item.is_read).length))
      .catch(() => setUnreadNotifications(0));
    const intervalId = window.setInterval(() => {
      gamificationPlatformService.getNotifications()
        .then((items) => setUnreadNotifications(items.filter((item: { is_read: boolean }) => !item.is_read).length))
        .catch(() => undefined);
    }, 30000);
    return () => window.clearInterval(intervalId);
  }, []);

  useEffect(() => {
    setDrawerOpen(false);
    setOrgMenuOpen(false);
  }, [location.pathname]);

  const orgMatch = location.pathname.match(/^\/organizations\/([^/]+)/);
  const activeOrgId = orgMatch?.[1] || "";
  const activeOrg = organizations.find((org) => org.id === activeOrgId);
  const isCompanyRoute = Boolean(activeOrgId);

  const personalItems = [
    { to: "/home", label: "Trang chủ", icon: Home },
    { to: "/profile", label: "Hồ sơ", icon: UserRound },
    { to: "/settings", label: "Cài đặt", icon: Settings },
  ];

  const companyItems = activeOrgId
    ? [
        { to: `/organizations/${activeOrgId}/workspace`, label: "Tổng quan", icon: Building2 },
        { to: `/organizations/${activeOrgId}/attendance`, label: "Chấm công", icon: ClipboardCheck },
        { to: `/organizations/${activeOrgId}/leave`, label: "Nghỉ phép", icon: CalendarDays },
        { to: `/organizations/${activeOrgId}/life-hub`, label: "LIFEY World", icon: Home },
      ]
    : [];

  const navItems = isCompanyRoute ? companyItems : personalItems;

  async function handleLogout() {
    if (logoutLoading) return;
    setLogoutLoading(true);
    try {
      await logout();
      setLogoutOpen(false);
      navigate("/", { replace: true });
    } finally {
      setLogoutLoading(false);
    }
  }

  return (
    <div className="app-layout">
      <aside className={`app-sidebar ${drawerOpen ? "open" : ""}`}>
        <div className="app-sidebar-brand">
          <Link to="/home" className="app-brand-link">
            <span className="app-brand-mark">🪶</span>
            <strong>LIFEY</strong>
          </Link>
          <button className="app-sidebar-close" type="button" onClick={() => setDrawerOpen(false)} aria-label="Đóng menu">
            <X size={18} />
          </button>
        </div>

        <div className="app-workspace-switcher">
          <button type="button" onClick={() => setOrgMenuOpen((open) => !open)} aria-expanded={orgMenuOpen}>
            <span className="app-workspace-icon">{isCompanyRoute ? <Building2 size={18} /> : <UserRound size={18} />}</span>
            <span className="app-workspace-copy">
              <small>{isCompanyRoute ? "Company Workspace" : "Personal Workspace"}</small>
              <strong>{isCompanyRoute ? activeOrg?.name || "Tổ chức" : "Không gian của tôi"}</strong>
            </span>
            <ChevronDown size={15} />
          </button>
          {orgMenuOpen && (
            <div className="app-org-menu">
              <Link to="/home"><UserRound size={16} /> Personal Home</Link>
              <Link to="/organizations"><Building2 size={16} /> Tất cả tổ chức</Link>
              {organizations.map((org) => (
                <Link key={org.id} to={`/organizations/${org.id}/workspace`}>
                  <Building2 size={16} /> {org.name}
                </Link>
              ))}
            </div>
          )}
        </div>

        <nav className="app-sidebar-nav" aria-label="Điều hướng LIFEY">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = location.pathname === item.to || (item.to.includes("/workspace") && location.pathname.endsWith("/workspace"));
            return (
              <Link key={item.to} to={item.to} className={active ? "active" : ""}>
                <Icon size={18} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="app-sidebar-footer">
          <Link to="/notifications" className="app-sidebar-utility">
            <Bell size={18} /> Thông báo {unreadNotifications > 0 && <span className="app-nav-badge">{unreadNotifications}</span>}
          </Link>
          <button type="button" onClick={() => setLogoutOpen(true)}>
            <LogOut size={18} /> Thoát
          </button>
        </div>
      </aside>

      {drawerOpen && <button className="app-sidebar-overlay" type="button" aria-label="Đóng menu" onClick={() => setDrawerOpen(false)} />}

      <div className="app-main">
        <header className="app-topbar">
          <button className="app-menu-button" type="button" onClick={() => setDrawerOpen(true)} aria-label="Mở menu">
            <Menu size={20} />
          </button>
          <div className="app-topbar-breadcrumb">
            <span>{isCompanyRoute ? "Company Workspace" : "Personal Workspace"}</span>
            {isCompanyRoute && <strong>{activeOrg?.name || "Tổ chức"}</strong>}
          </div>
          <div className="app-topbar-actions">
            <button type="button" className="app-notification-button" aria-label="Thông báo" onClick={() => navigate("/notifications")}>
              <Bell size={18} />
              {unreadNotifications > 0 && <span className="app-notification-badge">{unreadNotifications}</span>}
            </button>
            <Link to="/profile" className="app-user-avatar" title="Hồ sơ">
              {user?.avatar ? <img src={userAvatarUrl(user.avatar)} alt="" /> : (user?.full_name?.slice(0, 1) || "L")}
            </Link>
          </div>
        </header>

        <main className="app-content">{children}</main>
      </div>

      <nav className="app-mobile-nav" aria-label="Điều hướng nhanh">
        <Link to="/home" className={!isCompanyRoute && location.pathname === "/home" ? "active" : ""}>
          <Home size={20} /><span>Home</span>
        </Link>
        <Link to="/organizations" className={location.pathname === "/organizations" ? "active" : ""}>
          <Building2 size={20} /><span>Tổ chức</span>
        </Link>
        {activeOrgId && (
          <Link to={`/organizations/${activeOrgId}/attendance`} className={location.pathname.includes("/attendance") ? "active" : ""}>
            <ClipboardCheck size={20} /><span>Chấm công</span>
          </Link>
        )}
        <Link to="/profile" className={location.pathname === "/profile" ? "active" : ""}>
          <UserRound size={20} /><span>Hồ sơ</span>
        </Link>
      </nav>
      <ConfirmDialog
        open={logoutOpen}
        title="Đăng xuất khỏi LIFEY?"
        message="Bạn có chắc chắn muốn đăng xuất khỏi LIFEY?"
        confirmLabel="Đăng xuất"
        cancelLabel="Hủy"
        danger
        loading={logoutLoading}
        onCancel={() => setLogoutOpen(false)}
        onConfirm={() => void handleLogout()}
      />
    </div>
  );
}
