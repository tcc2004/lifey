
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Building2,
  Plus,
  BriefcaseBusiness,
  RefreshCw,
} from "lucide-react";

import { organizationService } from "../services/organizationService";
import { membershipService } from "../services/membershipService";

import type {
  Organization,
  PersonalWorkspace,
} from "../types/organization";

import type { OrgInvitation } from "../types/membership";

import "./Organizations.css";

export default function Organizations() {
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [personalWorkspace, setPersonalWorkspace] =
    useState<PersonalWorkspace | null>(null);

  const [myInvitations, setMyInvitations] = useState<OrgInvitation[]>([]);

  const [organizationName, setOrganizationName] = useState("");
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function loadOrganizations() {
    try {
      setLoading(true);
      setError("");

      const [orgData, invList] = await Promise.all([
        organizationService.getOrganizations(),
        membershipService.getMyInvitations().catch(() => []),
      ]);

      setOrganizations(orgData.organizations || []);
      setPersonalWorkspace(orgData.personal_workspace || null);
      setMyInvitations(invList);
    } catch (err: any) {
      setError(
        err.response?.data?.message ||
        "Không thể tải danh sách tổ chức."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadOrganizations();
    const intervalId = window.setInterval(() => {
      void loadOrganizations();
    }, 15000);
    const handleFocus = () => void loadOrganizations();
    window.addEventListener("focus", handleFocus);
    return () => {
      window.clearInterval(intervalId);
      window.removeEventListener("focus", handleFocus);
    };
  }, []);

  async function handleCreateOrganization(event: FormEvent) {
    event.preventDefault();

    const name = organizationName.trim();

    if (name.length < 2) {
      setError("Tên tổ chức phải có ít nhất 2 ký tự.");
      return;
    }

    try {
      setCreating(true);
      setError("");
      setMessage("");

      const response = await organizationService.createOrganization(name);

      setOrganizations((current) => [
        response.organization,
        ...current.filter(
          (item) => item.id !== response.organization.id
        ),
      ]);

      setOrganizationName("");
      setMessage("Tạo tổ chức thành công.");
    } catch (err: any) {
      setError(
        err.response?.data?.message ||
        "Không thể tạo tổ chức."
      );
    } finally {
      setCreating(false);
    }
  }

  async function handleRespondInvite(
    invitationId: string,
    accept: boolean
  ) {
    setError("");
    setMessage("");

    try {
      const msg = accept
        ? await membershipService.acceptInvitation(invitationId)
        : await membershipService.rejectInvitation(invitationId);

      setMessage(msg);
      await loadOrganizations();
    } catch (err: any) {
      setError(
        err.response?.data?.message ||
        "Không thể xử lý lời mời."
      );
    }
  }

  return (
    <main className="organizations-page">
      <header className="organizations-header">
        <Link to="/home" className="organizations-back">
          <ArrowLeft size={18} />
          LIFEY Hub
        </Link>

        <div>
          <span className="organizations-eyebrow">
            LIFEY WORKSPACE
          </span>
          <h1>Chọn không gian</h1>
          <p>Một mình vẫn chill. Cùng team thì vui hơn.</p>
        </div>

        <button
          type="button"
          className="organizations-refresh"
          onClick={() => void loadOrganizations()}
          disabled={loading}
          title="Tải lại"
        >
          <RefreshCw size={17} />
        </button>
      </header>

      {error && (
        <div className="organizations-alert error">
          {error}
        </div>
      )}

      {message && (
        <div className="organizations-alert success">
          {message}
        </div>
      )}

      <section className="workspace-section">
        <div className="section-heading">
          <BriefcaseBusiness size={21} />
          <h2>Personal Workspace</h2>
        </div>

        {personalWorkspace ? (
          <div className="workspace-card personal-workspace">
            <div className="workspace-icon">
              <BriefcaseBusiness size={25} />
            </div>

            <div className="workspace-information">
              <h3>{personalWorkspace.name}</h3>
              <p>Chim, chuỗi, mission và dữ liệu riêng của bạn.</p>
            </div>

            <Link className="organization-open-button" to="/home">Mở LIFEY Hub</Link>
          </div>
        ) : (
          <p className="organizations-empty">
            Chưa có thông tin Personal Workspace.
          </p>
        )}
      </section>

      {/* Lời mời của tôi */}
      <section className="workspace-section">
        <div className="section-heading">
          <Building2 size={21} />
          <h2>Lời mời của tôi</h2>
          <span className="organization-count">
            {
              myInvitations.filter(
                (item) => item.status === "pending"
              ).length
            }
          </span>
        </div>

        {myInvitations.filter(
          (item) => item.status === "pending"
        ).length === 0 ? (
          <p className="organizations-empty">
            Hiện tại bạn đang solo flight 😎 — chưa có lời mời nào bay tới.
          </p>
        ) : (
          <div className="organization-grid">
            {myInvitations
              .filter((item) => item.status === "pending")
              .map((invitation) => (
                <article
                  className="organization-item"
                  key={invitation.id}
                >
                  <div className="organization-item-icon">
                    <Building2 size={25} />
                  </div>

                  <div className="organization-item-content">
                    <h3>{invitation.organization_name}</h3>
                    <p>{invitation.email}</p>
                    <span className="organization-item-status">
                      Vai trò: {invitation.role_label}
                    </span>
                  </div>

                  <div className="invitation-actions">
                    <button
                      type="button"
                      onClick={() =>
                        void handleRespondInvite(invitation.id, true)
                      }
                      disabled={creating}
                    >
                      Chấp nhận
                    </button>

                    <button
                      type="button"
                      onClick={() =>
                        void handleRespondInvite(invitation.id, false)
                      }
                      disabled={creating}
                    >
                      Từ chối
                    </button>
                  </div>
                </article>
              ))}
          </div>
        )}
      </section>

      <section className="workspace-section">
        <div className="section-heading">
          <Building2 size={21} />
          <h2>Tổ chức của bạn</h2>
          <span className="organization-count">
            {organizations.length}
          </span>
        </div>

        {loading ? (
          <div className="organizations-loading">
            Đang tải danh sách tổ chức...
          </div>
        ) : organizations.length === 0 ? (
          <div className="organizations-empty-card">
            <Building2 size={38} />
            <h3>Chưa có tổ chức nào — solo flight vẫn ổn</h3>
            <p>
              Tạo tổ chức mới để bắt đầu sử dụng LIFEY cùng đội ngũ.
            </p>
          </div>
        ) : (
          <div className="organization-grid">
            {organizations.map((organization) => (
              <article
                className="organization-item"
                key={organization.id}
              >
                <div className="organization-item-icon">
                  <Building2 size={25} />
                </div>

                <div className="organization-item-content">
                  <h3>{organization.name}</h3>
                  <p>{organization.slug}</p>
                  <span className="organization-item-status">
                    {organization.status === "active"
                      ? "Đang hoạt động"
                      : organization.status}
                  </span>
                </div>

                <Link
                  to={`/organizations/${organization.id}/workspace`}
                  className="organization-open-button"
                >
                  Mở Workspace
                </Link>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="create-organization-card">
        <div className="section-heading">
          <Plus size={21} />
          <h2>Tạo tổ chức mới</h2>
        </div>

        <p>
          Tạo không gian làm việc chung cho công ty hoặc đội ngũ của bạn.
        </p>

        <form
          className="create-organization-form"
          onSubmit={handleCreateOrganization}
        >
          <input
            value={organizationName}
            onChange={(event) => setOrganizationName(event.target.value)}
            placeholder="Nhập tên tổ chức"
            minLength={2}
            maxLength={100}
            required
          />

          <button type="submit" disabled={creating}>
            <Plus size={17} />
            {creating ? "Đang tạo..." : "Tạo tổ chức"}
          </button>
        </form>
      </section>
    </main>
  );
}
